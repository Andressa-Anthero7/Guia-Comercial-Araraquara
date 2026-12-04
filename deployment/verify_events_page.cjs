const { chromium } = require('../frontend/node_modules/@playwright/test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const origin = process.argv[2] || 'https://guiacomararaquara.com.br';
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(45000);
    const response = await page.goto(origin + '/eventos/');
    assert.equal(response.status(), 200);
    const html = await response.text();
    assert(html.includes('data-gca-server-content'));
    assert(html.includes('href="https://guiacomararaquara.com.br/eventos/"'));
    await page.locator('#eventos').waitFor();
    assert.equal(await page.locator('#comercios').count(), 0);
    await page.reload();
    await page.locator('#eventos').waitFor();
    await page.locator('#header-logo').click();
    await page.locator('#comercios').waitFor();
    assert.equal(await page.locator('#eventos').count(), 0);
    await page.locator('#nav-item-eventos').click();
    await page.locator('#eventos').waitFor();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.locator('#mobile-menu-toggle').click();
    await page.locator('#mobile-nav-item-comercios').click();
    await page.locator('#comercios').waitFor();
    await page.goto(origin + '/#eventos');
    await page.waitForURL('**/eventos/');
    await page.locator('#eventos').waitFor();
    assert((await (await page.request.get(origin + '/sitemap.xml')).text()).includes(origin + '/eventos/'));
    const record = { origin, directAccess: true, reload: true, desktopNavigation: true, mobileNavigation: true, legacyLink: true, sitemap: true };
    fs.mkdirSync('docs/records/2026-10-15-events-page-v2', { recursive: true });
    fs.writeFileSync('docs/records/2026-10-15-events-page-v2/verification.json', JSON.stringify(record, null, 2));
    console.log(JSON.stringify(record));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exit(1); });
