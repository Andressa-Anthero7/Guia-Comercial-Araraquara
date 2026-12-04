const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const origin = process.env.GCA_LAYOUT_ORIGIN || 'http://127.0.0.1:3010';
const output = 'output/backoffice-v2/public-invitations';
(async () => {
  fs.mkdirSync(output, {recursive:true});
  const browser = await chromium.launch();
  const context = await browser.newContext();
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const local = origin.includes('127.0.0.1');
  const stage = local ? 'local' : 'production';
  try {
    if (local) await page.route('**/api/**', async route => {
      const url = new URL(route.request().url());
      const response = await context.request.get('https://guiacomararaquara.com.br' + url.pathname + url.search);
      await route.fulfill({response});
    });
    await page.goto(origin);
    await page.waitForLoadState("networkidle");
    await expect(page.locator('[id^="business-card-"]').first()).toBeVisible({timeout:30000});
    const checks = [];
    for (const [width, columns] of [[1440,3],[800,2],[390,1]]) {
      await page.setViewportSize({width,height:1000});
      for (const grid of await page.locator('#comercios .grid').all()) {
        const businesses = await grid.locator('[id^="business-card-"]').count();
        if (!businesses) continue;
        const vacancies = (columns - businesses % columns) % columns;
        await expect(grid.locator('article[aria-label^="Convite para anunciar"]:visible')).toHaveCount(vacancies);
        checks.push({width,businesses,invitations:vacancies});
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.locator('#comercios').screenshot({path:`${output}/${stage}-${width}.png`});
    }
    await page.setViewportSize({width:1440,height:1000});
    for (const name of ['Quero aparecer em destaque','Cadastrar minha empresa']) {
      const button = page.getByRole('button',{name,exact:true});
      if (await button.count() && await button.first().isVisible()) {
        await page.waitForLoadState("networkidle");
        await button.first().click();
        await expect(page.locator('#form-business-name')).toBeVisible();
        await page.goto(origin);
    await page.waitForLoadState("networkidle");
        await expect(page.locator('[id^="business-card-"]').first()).toBeVisible();
      }
    }
    expect(errors).toEqual([]);
    const result = {origin,checks,errors,registrationOpened:true};
    fs.writeFileSync(`${output}/${stage}.json`,JSON.stringify(result,null,2));
    console.log(JSON.stringify(result));
  } finally {
    await page.unrouteAll({behavior:'wait'});
    await browser.close();
  }
})().catch(error => { console.error(error.message); process.exitCode=1; });
