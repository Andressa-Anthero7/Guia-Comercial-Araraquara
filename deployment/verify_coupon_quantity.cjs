const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const fs=require('node:fs');
const path=require('node:path');
const out=path.resolve(__dirname,'../output/backoffice-v2/coupon-quantity');
(async()=>{
 const browser=await chromium.launch();const results=[];
 try {
  const accounts=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../output/backoffice-v2/paid-access/credentials.private.json'),'utf8'));
  for(const account of accounts){
   const context=await browser.newContext({baseURL:'https://guiacomararaquara.com.br'});
   const page=await context.newPage();const errors=[];page.on('pageerror',error=>errors.push(error.message));
   await page.goto('/area-do-anunciante/cupons');
   await page.getByLabel('Usuario',{exact:true}).fill(account.username);
   await page.getByLabel('Senha',{exact:true}).fill(account.password);
   await page.getByRole('button',{name:'Entrar',exact:true}).click();
   await expect(page.getByRole('button',{name:'Novo cupom',exact:true})).toBeEnabled({timeout:20000});
   await page.getByRole('button',{name:'Novo cupom',exact:true}).click();
   await expect(page.getByLabel('Quantidade total',{exact:true})).toHaveValue('100');
   await page.getByLabel('Quantidade total',{exact:true}).fill('25');
   await page.getByLabel('Título *',{exact:true}).fill('Oferta de demonstração');
   await page.getByLabel('Descrição *',{exact:true}).fill('Prévia visual de uma oferta. Rascunho não publicado.');
   const preview=page.getByRole('article',{name:'Prévia do cupom individual',exact:true});
   await expect(preview).toContainText(account.business);
   await expect(preview).toContainText('Oferta de demonstração');
   await expect(preview).toContainText('EXEMPLO · SEM VALOR');
   await expect(preview.getByAltText('Guia Comercial Araraquara')).toBeVisible();
   const widths=[];
   for(const width of [1440,390,320]){
    await page.setViewportSize({width,height:900});await preview.scrollIntoViewIfNeeded();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await preview.screenshot({path:path.join(out,`preview-${account.username}-${width}.png`)});widths.push(width);
   }
   page.once('dialog',dialog=>dialog.accept());
   await page.getByRole('button',{name:'Cancelar',exact:true}).click();
   await page.getByRole('button',{name:'Sair',exact:true}).click();
   expect(errors).toEqual([]);results.push({account:account.username,widths,preview:true,quantity:true,draftDiscarded:true,errors});
   await context.close();
  }
  fs.writeFileSync(path.join(out,'production.json'),JSON.stringify(results,null,2));console.log(JSON.stringify(results));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});
