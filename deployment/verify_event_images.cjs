const { chromium } = require('../frontend/node_modules/@playwright/test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(45000);
    await page.goto('https://guiacomararaquara.com.br/eventos/', { waitUntil: 'domcontentloaded' });
    await page.locator('[data-event-cover] img').first().waitFor();
    await page.waitForFunction(() => [...document.querySelectorAll('[data-event-cover] img')].every(img => img.complete && img.naturalWidth > 0));
    const images = await page.locator('[data-event-cover] img').evaluateAll(imgs => imgs.map(img => ({src: img.src, width: img.naturalWidth, height: img.naturalHeight, fit: getComputedStyle(img).objectFit})));
    assert(images.length > 0);
    assert(images.every(img => img.width > 0 && img.fit === 'contain'));
    const output = 'docs/records/2026-10-15-event-images';
    fs.mkdirSync(output, {recursive: true});
    await page.screenshot({path: output + '/desktop.png', fullPage: true});
    await page.setViewportSize({width:390, height:844});
    await page.screenshot({path: output + '/mobile.png', fullPage: true});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    fs.writeFileSync(output + '/verification.json', JSON.stringify({ images, mobileWithoutOverflow: true }, null, 2));
    console.log(JSON.stringify({images, mobileWithoutOverflow: true}));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exit(1); });
