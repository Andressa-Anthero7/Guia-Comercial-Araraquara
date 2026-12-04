const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const origin = process.argv[2] || 'http://127.0.0.1:3000';
const production = origin.startsWith('https://');
const output = path.resolve(process.env.GCA_MAP_RECORD_DIR || path.join(__dirname, '../docs/records/2026-10-15-business-map'));

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch();
  const result = { origin, checks: [] };
  try {
    const context = await browser.newContext({ serviceWorkers: 'block', geolocation: { latitude: -21.7946, longitude: -48.1756 }, permissions: ['geolocation'] });
    if (!production) {
      const response = await context.request.get('https://guiacomararaquara.com.br/api/businesses/');
      const businesses = (await response.json()).slice(0, 16);
      await context.route(url => url.origin === origin && url.pathname.startsWith('/api/'), async route => {
        const url = new URL(route.request().url());
        if (url.pathname === '/api/businesses/') return route.fulfill({ json: businesses });
        if (url.pathname === '/api/map/locations/') {
          const ids = url.searchParams.get('ids').split(',');
          return route.fulfill({ json: { locations: Object.fromEntries(ids.map(id => [id, { lat: -21.79 + businesses.findIndex(b => String(b.id) === id) * .001, lng: -48.17, approximate: true }])) } });
        }
        if (url.pathname === '/api/map/config/') {
          const response = await context.request.get('https://guiacomararaquara.com.br/api/map/config/');
          return route.fulfill({ json: await response.json() });
        }
        if (url.pathname.startsWith('/api/map/')) return route.continue();
        return route.fulfill({ response: await context.request.get('https://guiacomararaquara.com.br' + url.pathname + url.search) });
      });
    }
    const page = await context.newPage();
    const pageErrors = [];
    page.on('pageerror', e => pageErrors.push(e.message.replace(/key=[^&\s]+/g, 'key=REDACTED')));
    console.log('Loading page'); await page.goto(origin, { waitUntil: 'domcontentloaded' });
    await expect(page.locator('[id^="business-card-"]').first()).toBeVisible({ timeout: 60000 });
    console.log('Opening map'); await page.locator('#directory-map-view').click();
    console.log('Checking map'); await expect(page.locator('#advertiser-map .gm-style')).toBeVisible({ timeout: 45000 });
    await expect(page.locator('[data-map-business]').first()).toBeVisible({ timeout: 60000 });
    console.log('Checkpoint', result.checks.length + 1); result.checks.push('Google Maps renders and advertiser markers/list are available');
    await page.locator('#near-me').click();
    await expect(page.getByRole('list', { name: 'Anunciantes por proximidade' })).toBeVisible();
    await expect(page.getByText('Precisão informada pelo aparelho:', { exact: false })).toBeVisible();
    // Wait until geocoding completes before checking the final sort order.
    await expect(page.getByRole('status').filter({ hasText: 'Carregando endereços' })).toHaveCount(0, { timeout: 900000 });
    const distances = await page.locator('[data-distance]').evaluateAll(nodes => nodes.map(n => Number(n.dataset.distance)));
    expect(distances.length).toBeGreaterThan(0);
    expect(distances).toEqual([...distances].sort((a, b) => a - b));
    result.located = await page.locator('section[aria-label="Mapa de anunciantes"] p[role="status"]').textContent();
    console.log('Checkpoint', result.checks.length + 1); result.checks.push('Optional device position sorts by real straight-line distance');
    const card = page.locator('[data-map-business]').first();
    await expect(card.getByRole('link', { name: 'Como chegar' })).toHaveAttribute('href', /^https:\/\/www.google.com\/maps\/dir\//);
    await expect(card.getByRole('link', { name: 'Ver anunciante' })).toHaveAttribute('href', /empresa|visualizar|guiacomararaquara/);
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 900 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
    await page.locator('#advertiser-map').scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(output, production ? 'production-mobile.png' : 'local-mobile.png') });
    console.log('Checkpoint', result.checks.length + 1); result.checks.push('Directions, business links and mobile layout work');
    await page.getByRole('button', { name: 'Remover minha localização' }).click();
    await expect(page.locator('[data-distance]')).toHaveCount(0);
    await page.evaluate(() => { navigator.geolocation.getCurrentPosition = (_ok, fail) => fail({ code: 1 }); });
    await page.locator('#near-me').click();
    await expect(page.getByText('Permissão de localização negada.', { exact: false })).toBeVisible();
    await expect(page.locator('#advertiser-map .gm-style')).toBeVisible();
    console.log('Checkpoint', result.checks.length + 1); result.checks.push('Denied permission preserves map and does not show fabricated distances');
    const search = page.getByRole('searchbox', { name: 'Pesquisar anunciantes' });
    await search.fill('zzzzmapainexistente');
    await expect(page.locator('[data-map-business]')).toHaveCount(0);
    await expect(page.getByText('Nenhum endereço confirmado para estes filtros.', { exact: false })).toBeVisible();
    await search.fill('');
    await expect(page.locator('[data-map-business]').first()).toBeVisible();
    await page.locator('#directory-list-view').click();
    await expect(page.locator('[id^="business-card-"]').first()).toBeVisible();
    console.log('Checkpoint', result.checks.length + 1); result.checks.push('Search filters update map and original directory remains available');
    expect(pageErrors).toEqual([]);
    if (production) {
      const robots = await context.request.get(origin + '/robots.txt'); expect(robots.status()).toBe(200);
      const sitemap = await context.request.get(origin + '/sitemap.xml'); expect(sitemap.status()).toBe(200);
      const html = await (await context.request.get(origin + '/')).text(); expect(html).toContain('data-gca-server-content');
      console.log('Checkpoint', result.checks.length + 1); result.checks.push('Public server-rendered SEO HTML, robots and sitemap preserved');
    }
    fs.writeFileSync(path.join(output, production ? 'production-verification.json' : 'local-verification.json'), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(String(error).replace(/key=[^&\s]+/g, 'key=REDACTED')); process.exitCode = 1; });
