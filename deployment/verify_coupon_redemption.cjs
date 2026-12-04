const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const fs=require('node:fs');
const path=require('node:path');
const out=path.resolve(__dirname,'../output/backoffice-v2/coupon-redemption');
(async()=>{
  const browser=await chromium.launch();
  try {
    const context=await browser.newContext({baseURL:'https://guiacomararaquara.com.br'});
    const anonymous=await context.request.get('/api/advertiser/vouchers/');
    expect([401,403]).toContain(anonymous.status());
    const secret=JSON.parse(fs.readFileSync(path.join(out,'session.private.json'),'utf8'));
    await context.addCookies([{name:'sessionid',value:secret.session,domain:'guiacomararaquara.com.br',path:'/',secure:true,httpOnly:true,sameSite:'Lax'}]);
    const page=await context.newPage();const errors=[];page.on('pageerror',error=>errors.push(error.message));
    const response=await context.request.get('/api/advertiser/vouchers/');
    expect(response.status()).toBe(200);expect(response.headers()['cache-control']).toContain('no-store');
    const data=await response.json();expect(Array.isArray(data.results)).toBe(true);
    const checks=[];
    for(const width of [1440,390,320]){
      await page.setViewportSize({width,height:900});
      await page.goto('/area-do-anunciante/cupons');
      await expect(page.getByRole('heading',{name:'Resgate no caixa',exact:true})).toBeVisible();
      await expect(page.getByRole('button',{name:'Consultar',exact:true})).toBeEnabled();
      await expect(page.getByRole('button',{name:'Ler QR Code',exact:true})).toBeVisible();
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
      await page.screenshot({path:path.join(out,`production-cashier-${width}.png`),fullPage:true});
      checks.push({width,cashierVisible:true,overflow:false});
    }
    await page.getByLabel('Localizar cupom').fill('NAOEXISTE-AUDITORIA');
    await page.getByRole('button',{name:'Consultar',exact:true}).click();
    await expect(page.getByText('Nenhum cupom emitido encontrado nesta consulta.',{exact:true})).toBeVisible();
    expect(errors).toEqual([]);
    const result={at:new Date().toISOString(),account:'sol.automotivo',checks,anonymousDenied:true,privateNoStore:true,search:true,errors,readOnly:true};
    fs.writeFileSync(path.join(out,'production.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result));
    await context.close();
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});
