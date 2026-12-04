const {chromium, expect} = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
(async () => {
 const browser = await chromium.launch();
 try {
  const page = await browser.newPage();
  page.setDefaultTimeout(45000);
  await page.goto('https://guiacomararaquara.com.br/eventos/', {waitUntil:'domcontentloaded'});
  await expect(page.locator('#events-title')).toBeFocused({timeout:45000});
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(0);
  await page.locator('#faq').scrollIntoViewIfNeeded();
  await page.reload({waitUntil:'domcontentloaded'});
  await expect(page.locator('#events-title')).toBeFocused({timeout:45000});
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(0);
  await page.setViewportSize({width:390,height:844});
  await page.locator('#faq').scrollIntoViewIfNeeded();
  await page.reload({waitUntil:'domcontentloaded'});
  await expect(page.locator('#events-title')).toBeFocused({timeout:45000});
  await expect.poll(() => page.evaluate(() => scrollY)).toBe(0);
  const output = 'docs/records/2026-10-15-events-focus';
  await page.screenshot({path: output + '/mobile.png'});
  const result = {directAccessAtTop:true, reloadAtTop:true, headingFocused:true, mobileAtTop:true};
  fs.writeFileSync(output + '/verification.json',JSON.stringify(result,null,2));
  console.log(JSON.stringify(result));
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
