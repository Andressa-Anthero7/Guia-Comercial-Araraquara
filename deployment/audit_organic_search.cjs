const { chromium } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const output = path.resolve(__dirname, '../docs/records/2026-10-14-organic-search-audit');
async function inspect(page) {
  return page.evaluate(() => ({
    url: location.href, title: document.title,
    description: document.querySelector('meta[name="description"]')?.content || null,
    canonical: document.querySelector('link[rel="canonical"]')?.href || null,
    robots: document.querySelector('meta[name="robots"]')?.content || null,
    structuredData: document.querySelectorAll('script[type="application/ld+json"]').length,
    headings: [...document.querySelectorAll('h1')].map(e => e.textContent),
    cards: document.querySelectorAll('[id^="business-card-"]').length,
    businessLinks: [...document.querySelectorAll('a[href]')].map(e => e.getAttribute('href')).filter(h => h.includes('empresa=') || h.includes('/empresa/')),
  }));
}
(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch();
  const results = {};
  try {
    for (const origin of ['http://127.0.0.1:3000', 'https://guiacomararaquara.com.br']) {
      const context = await browser.newContext({ serviceWorkers: 'block' });
      if (origin.includes('127.')) await context.route('**/api/**', async route => {
        const url = new URL(route.request().url());
        const response = await context.request.get('https://guiacomararaquara.com.br' + url.pathname + url.search);
        await route.fulfill({ response });
      });
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      const response = await page.goto(origin, { waitUntil: 'domcontentloaded' });
      await page.locator('[id^="business-card-"]').first().waitFor({ timeout: 60000 });
      const entry = { status: response.status(), rendered: await inspect(page), errors, files: {} };
      const html = await response.text();
      entry.rawHtml = { canonical: /rel=["']canonical/.test(html), structuredData: html.includes('application/ld+json'), rootEmpty: html.includes('<div id="root"></div>'), xRobotsTag: response.headers()['x-robots-tag'] || null };
      for (const resource of ['/robots.txt', '/sitemap.xml', '/auditoria-seo-rota-inexistente', '/backoffice']) {
        const res = await context.request.get(origin + resource);
        const body = await res.text();
        entry.files[resource] = { status: res.status(), type: res.headers()['content-type'], xRobotsTag: res.headers()['x-robots-tag'] || null, ...(resource.endsWith('.txt') || resource.endsWith('.xml') ? { body } : { noindex: /noindex/i.test(body) }) };
      }
      if (!origin.includes('127.')) {
        entry.aliases = [];
        for (const alias of ['http://guiacomararaquara.com.br/', 'https://www.guiacomararaquara.com.br/']) {
          const res = await context.request.get(alias, { maxRedirects: 0 });
          entry.aliases.push({ url: alias, status: res.status(), location: res.headers().location || null });
        }
        const business = await context.request.get(origin + '/api/businesses/');
        const data = await business.json();
        const items = Array.isArray(data) ? data : data.results || [];
        const sample = items.find(e => e.status === 'active' && e.plan_type === 'free');
        if (sample) {
          await page.goto(origin + '/?empresa=' + encodeURIComponent(sample.slug));
          await page.getByRole('heading', { name: sample.name, exact: true }).last().waitFor({ timeout: 60000 });
          entry.businessSample = { slug: sample.slug, name: sample.name, ...(await inspect(page)) };
        }
      }
      results[origin] = entry;
      await context.unrouteAll({ behavior: 'ignoreErrors' });
      await context.close();
    }
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify(results, null, 2));
    console.log(JSON.stringify(results, null, 2));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
