const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const origin = process.argv[2] || 'http://127.0.0.1:8001';
const production = origin === 'https://guiacomararaquara.com.br';
const output = path.resolve(__dirname, '../docs/records/2026-10-15-google-search-check');

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch();
  const result = { origin, checks: [], errors: [] };
  try {
    const context = await browser.newContext({ serviceWorkers: 'block' });
    const api = await context.request.get(origin + '/api/businesses/');
    expect(api.status()).toBe(200);
    const payload = await api.json();
    const businesses = (Array.isArray(payload) ? payload : payload.results).filter(b => b.status === 'active');
    expect(businesses.length).toBeGreaterThan(0);
    const sample = businesses.find(b => b.plan_type === 'free') || businesses[0];
    const companyPath = '/empresa/' + sample.slug + '/';
    const sitemap = await context.request.get(origin + '/sitemap.xml');
    expect(sitemap.status()).toBe(200);
    expect(sitemap.headers()['content-type']).toContain('xml');
    const xml = await sitemap.text();
    const urls = [...xml.matchAll(/<loc>(.*?)<\/loc>/g)].map(m => m[1]);
    expect(new Set(urls).size).toBe(urls.length);
    expect(urls.sort()).toEqual(['https://guiacomararaquara.com.br/', ...businesses.map(b => 'https://guiacomararaquara.com.br/empresa/' + b.slug + '/')].sort());
    result.sitemapUrls = urls.length;
    result.checks.push('Sitemap exactly matches active businesses plus home');
    const robots = await context.request.get(origin + '/robots.txt');
    const rules = await robots.text();
    expect(robots.status()).toBe(200);
    expect(rules).not.toContain('Disallow: /backoffice');
    expect(rules).toContain('Sitemap: https://guiacomararaquara.com.br/sitemap.xml');
    result.checks.push('Administrative HTML can be crawled for noindex');

    for (const old of ['/?empresa=' + sample.slug + '&utm_source=seo-test', '/?empresa=' + sample.id + '&utm_source=seo-test', companyPath.slice(0, -1) + '?utm_source=seo-test', '/index.html?utm_source=seo-test']) {
      const res = await context.request.get(origin + old, { maxRedirects: 0 });
      expect(res.status()).toBe(301);
      expect(res.headers().location).toBe('https://guiacomararaquara.com.br' + (old.startsWith('/index') ? '/' : companyPath) + '?utm_source=seo-test');
    }
    result.checks.push('Legacy slug/id and slash redirects preserve campaign parameters');
    for (const missing of ['/empresa/auditoria-seo-inexistente/', '/?empresa=auditoria-seo-inexistente']) {
      const res = await context.request.get(origin + missing);
      expect(res.status()).toBe(404);
      expect(res.headers()['x-robots-tag']).toContain('noindex');
    }
    result.checks.push('Unknown businesses return HTTP 404 with noindex');
    for (const admin of ['/backoffice', '/anunciante/login', '/area-do-anunciante', '/admin/', '/admin/login/']) {
      const res = await context.request.get(origin + admin);
      expect(res.headers()['x-robots-tag']).toContain('noindex');
      expect(res.headers()['cache-control']).toContain('no-store');
    }
    result.checks.push('Management and Django admin have noindex and no-store');
    if (production) {
      result.redirects = [];
      for (const alias of ['http://guiacomararaquara.com.br', 'http://www.guiacomararaquara.com.br', 'https://www.guiacomararaquara.com.br']) {
        const res = await context.request.get(alias + companyPath + '?utm_source=seo-test', { maxRedirects: 0 });
        expect(res.status()).toBe(301);
        expect(res.headers().location).toBe(origin + companyPath + '?utm_source=seo-test');
        result.redirects.push({ from: alias, to: res.headers().location, status: res.status() });
      }
      result.checks.push('HTTP and www consolidate to HTTPS without www');
      const health = await context.request.get(origin + '/api/health/');
      expect(health.status()).toBe(200);
      expect((await health.json()).status).toBe('ok');
    }

    const noJs = await browser.newContext({ javaScriptEnabled: false });
    const staticPage = await noJs.newPage();
    await staticPage.goto(origin);
    await expect(staticPage.locator('[data-gca-server-content]')).toBeVisible();
    await expect(staticPage.locator('[data-gca-server-content] a[href^="/empresa/"]')).toHaveCount(businesses.length);
    await expect(staticPage.locator('#gca-page-loading')).toBeHidden();
    await staticPage.goto(origin + companyPath);
    await expect(staticPage.locator('h1')).toHaveText(sample.name);
    await expect(staticPage.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://guiacomararaquara.com.br' + companyPath);
    await expect(staticPage.locator('[data-gca-server-content]')).toContainText(sample.street);
    result.serverTitle = await staticPage.title();
    await staticPage.screenshot({ path: path.join(output, (production ? 'production' : 'local') + '-without-js.png'), fullPage: true });
    result.checks.push('Home and individual company content visible without JavaScript');

    const page = await context.newPage();
    page.on('pageerror', error => result.errors.push(error.message));
    await page.goto(origin);
    await expect(page.locator('[id^="business-card-"]').first()).toBeVisible({ timeout: 60000 });
    await expect(page.locator('#gca-page-loading')).toHaveCount(0, { timeout: 20000 });
    expect(await page.locator('[id^="business-card-"]').count()).toBe(businesses.length);
    await expect(page.locator('[id^="business-card-"] h3 a[href^="/empresa/"]')).toHaveCount(businesses.length);
    await page.locator('#business-card-' + sample.id + ' h3 a').click();
    await expect(page.locator('#landing-business-name')).toHaveText(sample.name, { timeout: 60000 });
    await expect(page.locator('#gca-page-loading')).toHaveCount(0, { timeout: 20000 });
    expect(await page.title()).toBe(result.serverTitle);
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://guiacomararaquara.com.br' + companyPath);
    expect(await page.locator('link[rel="canonical"]').count()).toBe(1);
    expect(await page.locator('meta[name="description"]').count()).toBe(1);
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 900 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
    await page.screenshot({ path: path.join(output, (production ? 'production' : 'local') + '-company-mobile.png'), fullPage: true });
    await page.reload();
    await expect(page.locator('#landing-business-name')).toHaveText(sample.name, { timeout: 60000 });
    result.checks.push('Crawlable card links, company navigation/reload, matching metadata and mobile layout');
    await page.goto(origin + '/backoffice');
    await expect(page.getByRole('heading', { name: 'Acesso ao backoffice' })).toBeVisible({ timeout: 30000 });
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/);
    result.checks.push('Backoffice login still works and retains noindex');

    if (production) {
      await page.goto('https://carmelo.guiacomararaquara.com.br/');
      await expect(page.locator('#landing-business-name')).toBeVisible({ timeout: 60000 });
      result.customerSubdomain = { url: page.url(), name: await page.locator('#landing-business-name').textContent() };
      expect(page.url()).toContain('carmelo.guiacomararaquara.com.br');
      result.checks.push('Existing paid customer subdomain preserved');
    }
    expect(result.errors).toEqual([]);
    fs.writeFileSync(path.join(output, (production ? 'production' : 'local') + '-verification.json'), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });

