const {chromium} = require('../frontend/node_modules/@playwright/test');
const fs = require('fs');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

(async () => {
  const browser = await chromium.launch({headless:true});
  const results = {};
  try {
    const page = await browser.newPage();
    await page.route('**/assets/index-*.js', async route => {await delay(1500); await route.continue();});
    await page.route('**/api/businesses/', async route => {await delay(1500); await route.continue();});
    await page.goto('https://guiacomararaquara.com.br/', {waitUntil:'domcontentloaded'});
    await page.locator('#gca-page-loading').waitFor({state:'visible'});
    results.initial_loader = await page.locator('#gca-page-loading p').textContent();
    await page.locator('[id^="business-card-"]').first().waitFor({timeout:30000});
    await page.locator('#gca-page-loading').waitFor({state:'detached',timeout:20000});
    results.loaded_cards = await page.locator('[id^="business-card-"]').count();
    results.root_interactive = await page.locator('#root').evaluate(root => !root.inert && !root.hasAttribute('aria-busy'));
    if (!results.root_interactive) throw Error('Root remains blocked');
    await page.unrouteAll();
    await page.goto('https://guiacomararaquara.com.br/backoffice',{waitUntil:'domcontentloaded'});
    await page.getByRole('heading',{name:'Acesso ao backoffice'}).waitFor({timeout:30000});
    await page.locator('#gca-page-loading').waitFor({state:'detached',timeout:15000});
    results.login_ready = true;

    const failure = await browser.newPage();
    await failure.route('**/api/**', route => route.fulfill({status:503,contentType:'application/json',body:'{"detail":"simulated failure"}'}));
    await failure.goto('https://guiacomararaquara.com.br/',{waitUntil:'domcontentloaded'});
    await failure.locator('#gca-page-loading').waitFor({state:'detached',timeout:20000});
    await failure.getByRole('button',{name:'Tentar novamente',exact:true}).waitFor();
    results.api_failure_retry_visible = true;

    const noJs = await browser.newPage({javaScriptEnabled:false});
    await noJs.goto('https://guiacomararaquara.com.br/',{waitUntil:'domcontentloaded'});
    if(await noJs.locator('#gca-page-loading').isVisible()) throw Error('No-JavaScript loader blocks content');
    const fallbackText = await noJs.locator('body').innerText();
    if (!fallbackText.includes('Ative o JavaScript')) throw Error('Missing no-JavaScript fallback: ' + fallbackText.slice(0,300));
    results.no_javascript_fallback_visible = true;
    fs.writeFileSync('docs/records/2026-10-13-page-loading/verification.json',JSON.stringify(results,null,2));
    console.log(JSON.stringify(results));
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exit(1);});
