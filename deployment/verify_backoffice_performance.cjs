const { chromium } = require('../frontend/node_modules/@playwright/test');
const fs = require('fs');

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext();
    await context.addCookies([{name: 'sessionid', value: process.env.GCA_VERIFY_SESSION, domain: 'guiacomararaquara.com.br', path: '/', secure: true, httpOnly: true, sameSite: 'Lax'}]);
    const page = await context.newPage();
    const errors = [], requests = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('response', response => {
      if (response.url().includes('/api/backoffice/')) requests.push({path: new URL(response.url()).pathname, status: response.status()});
    });
    const started = Date.now();
    await page.goto('https://guiacomararaquara.com.br/backoffice', {waitUntil: 'networkidle', timeout: 60000});
    await page.locator('.mg-stats').waitFor({timeout: 30000});
    const result = {dashboard_ms: Date.now() - started, requests, errors};
    for (let index = 0; index < 3; index++) {
      const started = Date.now();
      const response = await context.request.get('https://guiacomararaquara.com.br/api/backoffice/businesses/');
      const body = await response.body();
      result['list_' + index] = {status: response.status(), ms: Date.now() - started, bytes: body.length};
      if (response.status() !== 200 || body.length > 2000000 || body.includes(Buffer.from('data:image'))) throw Error('Business listing failed');
      if (index === 0) {
        const row = JSON.parse(body).find(row => row.image_url.includes('/api/backoffice/businesses/'));
        if (!row) throw Error('No image fixture found');
        const image = await context.request.get(row.image_url);
        result.image = {status: image.status(), type: image.headers()['content-type']};
        if (image.status() !== 200 || !image.headers()['content-type'].startsWith('image/')) throw Error('Image failed');
      }
    }
    if (errors.length || requests.some(request => request.status >= 500)) throw Error(JSON.stringify(result));
    fs.writeFileSync('docs/records/2026-10-13-backoffice-performance/browser.json', JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exit(1);});
