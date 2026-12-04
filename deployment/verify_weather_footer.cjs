const {chromium, expect} = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch();
  const checks = [];
  const output = path.resolve(__dirname, '../output/backoffice-v2/weather-footer');
  fs.mkdirSync(output, {recursive: true});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('https://guiacomararaquara.com.br/');
    const weather = page.getByLabel('Tempo em Araraquara', {exact: true});
    await expect(weather).toContainText('agora', {timeout: 20000});
    await expect(weather).toContainText('Hoje:');
    await expect(weather).toContainText('Consultado às');
    const credit = page.locator('footer p').last();
    await expect(credit).toHaveText('Desenvolvido por Alytha Labs — tecnologia personalizada para empresa.');
    for (const width of [1440, 768, 390, 320]) {
      await page.setViewportSize({width, height: 900});
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.locator('header').screenshot({path: path.join(output, `header-${width}.png`)});
      checks.push({width, noOverflow: true});
    }
    await credit.scrollIntoViewIfNeeded();
    await page.locator('footer').screenshot({path: path.join(output, 'footer.png')});
    await page.route('https://wttr.in/**', route => route.abort());
    await page.reload();
    await expect(weather).toContainText('Tempo indisponível no momento');
    await expect(weather).not.toContainText('agora');
    for (const route of ['/ba', '/backoffic']) {
      const response = await page.goto('https://guiacomararaquara.com.br' + route);
      expect(response.status()).toBe(404);
      await expect(page.getByRole('heading', {name: 'Página não encontrada'})).toBeVisible();
    }
    await page.goto('https://guiacomararaquara.com.br/backoffice/');
    await expect(page.getByRole('button', {name: 'Entrar', exact: true})).toBeVisible();
    expect(errors).toEqual([]);
    const result = {liveWeather: true, sourceLinked: true, footerCredit: true, unavailableState: true, checks, real404: true, backofficeLoginPage: true, errors};
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exit(1); });
