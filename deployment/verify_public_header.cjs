const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch();const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const checks=[];
 for(const width of [1440,390,320]){
  await page.setViewportSize({width,height:900});
  await page.goto('https://guiacomararaquara.com.br/');
  await expect(page.locator('[id^="business-card-"]').first()).toBeVisible({timeout:30000});
  if(width<768)await page.locator('#mobile-menu-toggle').click();
  await expect(page.getByRole('button',{name:'Backoffice',exact:true})).toHaveCount(0);
  await expect(page.locator('a[href*="backoffice"]')).toHaveCount(0);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  checks.push({width,backofficeAbsent:true,overflow:false});
 }
 await page.goto('https://guiacomararaquara.com.br/backoffice/');
 await expect(page.locator('input[type="password"]')).toBeVisible({timeout:30000});
 await expect(page.getByRole('button',{name:'Entrar',exact:true})).toBeVisible();
 expect(errors).toEqual([]);
 const result={checks,directLogin:true,errors};fs.writeFileSync('output/backoffice-v2/public-2310/production.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
