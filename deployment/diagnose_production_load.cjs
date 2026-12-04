const { chromium } = require('../frontend/node_modules/@playwright/test');

(async () => {
  const mobile = process.argv.includes('--mobile');
  const browser = await chromium.launch();
  const context = await browser.newContext(mobile
    ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
    : {});
  const page = await context.newPage();
  const api = [];
  const pending = new Map();
  page.on('request', req => {
    pending.set(req, Date.now());
  });
  page.on('requestfinished', async req => {
    const response = await req.response();
    api.push({
      type: req.resourceType(),
      path: new URL(req.url()).pathname,
      status: response?.status(),
      ms: Date.now() - pending.get(req),
      bytes: Number(response?.headers()['content-length'] || 0),
    });
  });
  await page.addInitScript(() => {
    sessionStorage.clear();
    sessionStorage.setItem('gca-verification-initialized', '1');
    window.__marks = {};
    const check = () => {
      const root = document.getElementById('root');
      if (!root) return;
      if (root.children.length && !window.__marks.root) window.__marks.root = performance.now();
      if (root.querySelector('[data-gca-server-content]') && !window.__marks.server) window.__marks.server = performance.now();
      if (root.querySelector('header') && root.querySelector('#comercios') && !window.__marks.shell) window.__marks.shell = performance.now();
      if (!document.getElementById('gca-page-loading') && !window.__marks.overlay) window.__marks.overlay = performance.now();
    };
    new MutationObserver(check).observe(document, {childList:true, subtree:true});
    setInterval(check, 20);
  });
  const start = Date.now();

  const response = await page.goto('https://guiacomararaquara.com.br/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#gca-page-loading', { state: 'detached', timeout: 25000 });
  await page.waitForTimeout(1000);
  const timing = await page.evaluate(() => {
    const nav = performance.getEntriesByType('navigation')[0].toJSON();
    const resources = performance.getEntriesByType('resource').map(e => ({
      type: e.initiatorType,
      name: new URL(e.name).pathname,
      ms: Math.round(e.duration),
      start: Math.round(e.startTime),
      bytes: e.transferSize,
      body: e.encodedBodySize,
    }));
    return { marks: window.__marks, nav: {
      fetchStart: nav.fetchStart, responseStart: nav.responseStart, responseEnd: nav.responseEnd,
      domInteractive: nav.domInteractive, domContentLoaded: nav.domContentLoadedEventEnd,
      load: nav.loadEventEnd, transferSize: nav.transferSize,
    }, resources };
  });
  console.log(JSON.stringify({
    device: mobile ? 'mobile' : 'desktop',
    status: response.status(),
    overlayMs: Date.now() - start,
    timing,
    requests: api.sort((a,b) => b.ms-a.ms).slice(0,20),
  }));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });