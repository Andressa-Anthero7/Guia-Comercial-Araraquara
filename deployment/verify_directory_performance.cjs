const { chromium } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const output = process.argv[2] || 'output/directory-performance-2026-11-26/verification.json';

(async () => {
  const browser = await chromium.launch();
  const mobile = process.argv.includes('--mobile');
  const context = await browser.newContext(mobile
    ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    : {});
  const page = await context.newPage();
  const api = [];
  const starts = new Map();
  page.on('request', request => { if (request.url().includes('/api/')) starts.set(request, Date.now()); });
  page.on('requestfinished', async request => {
    if (!request.url().includes('/api/')) return;
    const response = await request.response();
    const path = new URL(request.url()).pathname;
    const body = response ? await response.body().catch(() => Buffer.alloc(0)) : Buffer.alloc(0);
    const entry = { path, status: response?.status(), duration_ms: Date.now() - starts.get(request), response_bytes: body.length };
    if (path === '/api/businesses/directory/' && response?.ok()) {
      try {
        const directory = JSON.parse(body.toString('utf8'));
        Object.assign(entry, {
          page: directory.page,
          page_size: directory.page_size,
          pages: directory.pages,
          regular_count: directory.count,
          featured_count: directory.featured_count,
          regular_results: directory.results?.length,
        });
      } catch { /* The status and response size still describe the request. */ }
    }
    api.push(entry);
  });
  const start = Date.now();
  let result;
  try {
    await page.addInitScript(() => {
      if (sessionStorage.getItem('gca-verification-initialized')) return;
      sessionStorage.clear();
      sessionStorage.setItem('gca-verification-initialized', '1');
    });
    const response = await page.goto('https://guiacomararaquara.com.br/', { waitUntil: 'domcontentloaded' });
    const domContentLoadedMs = Date.now() - start;
    await page.waitForSelector('#gca-page-loading', { state: 'detached', timeout: 25000 });
    await page.waitForSelector('#regular-advertisers-title', { timeout: 10000 });
    const coldOverlayRemovedMs = Date.now() - start;
    let cachedOverlayRemovedMs = null;
    if (!mobile) {
      const warmStart = Date.now();
      await page.reload({ waitUntil: 'domcontentloaded' });
      await page.waitForSelector('#gca-page-loading', { state: 'detached', timeout: 25000 });
      await page.waitForSelector('#regular-advertisers-title', { timeout: 5000 });
      cachedOverlayRemovedMs = Date.now() - warmStart;
    }
    const regularCards = await page.locator('#comercios > div [id^="business-card-"]').evaluateAll(nodes => nodes.filter(node => !node.closest('[data-featured-carousel]')).length);
    const mapControls = await page.locator('#directory-map-view').count();
    result = { device: mobile ? 'mobile' : 'desktop', url: page.url(), status: response.status(), dom_content_loaded_ms: domContentLoadedMs,
      cold_overlay_removed_ms: coldOverlayRemovedMs, cached_overlay_removed_ms: cachedOverlayRemovedMs,
      regular_cards_visible: regularCards, map_controls: mapControls, api, title: await page.title() };
    if (response.status() !== 200) throw new Error(`Unexpected page status ${response.status()}`);
  } finally {
    await browser.close();
  }
  fs.mkdirSync(path.dirname(output), { recursive: true });
  fs.writeFileSync(output, JSON.stringify({ at: new Date().toISOString(), ...result }, null, 2));
  console.log(JSON.stringify(result));
})().catch(error => { console.error(error); process.exitCode = 1; });
