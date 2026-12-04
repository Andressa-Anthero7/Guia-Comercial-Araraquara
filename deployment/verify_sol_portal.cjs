/* Read-only production audit using a short-lived, server-issued SOL session. */
const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(__dirname, '../output/backoffice-v2/sol-audit');
const secret = JSON.parse(fs.readFileSync(path.join(out, 'session.private.json')));
const origin = 'https://guiacomararaquara.com.br';
(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ baseURL: origin });
  const errors = [];
  const results = [];
  try {
    await context.addCookies([{ name: 'sessionid', value: secret.session, domain: 'guiacomararaquara.com.br', path: '/', secure: true, httpOnly: true, sameSite: 'Lax' }]);
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('/area-do-anunciante');
    await expect(page.getByRole('heading', {name:'Visão geral', exact:true})).toBeVisible();
    const response = await context.request.get('/api/advertiser/portal/');
    expect(response.status()).toBe(200);
    const data = await response.json();
    fs.writeFileSync(path.join(out,'portal.private.json'), JSON.stringify(data));
    expect((await (await context.request.get('/api/auth/session/')).json()).username).toBe('sol.automotivo');
    expect(data.businesses.map(b=>b.id)).toEqual(secret.businesses.map(b=>b.id));
    const sections = ['Visão geral','Estabelecimentos','Anúncios','Cupons','Financeiro','Cadastro'];
    for (const width of [1440,390]) {
      await page.setViewportSize({width,height:900});
      for (const section of sections) {
        await page.getByRole('navigation',{name:'Navegação do anunciante'}).getByRole('link',{name:section,exact:true}).click();
        await expect(page.getByRole('heading',{name:section,exact:true})).toBeVisible();
        await page.reload();
        await expect(page.getByRole('heading',{name:section,exact:true})).toBeVisible();
        expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
        await page.screenshot({path:path.join(out,`${width}-${sections.indexOf(section)}.png`),fullPage:true});
        results.push({width,section,reload:true,overflow:false});
      }
    }
    await page.getByRole('link',{name:'Estabelecimentos',exact:true}).click();
    await page.getByRole('button',{name:'Editar dados',exact:true}).click();
    await expect(page.getByLabel('Nome *',{exact:true})).toHaveValue(data.businesses[0].name);
    await page.getByLabel('Complemento',{exact:true}).fill('Rascunho de auditoria — não salvo');
    page.once('dialog',dialog=>dialog.dismiss());
    await page.getByRole('link',{name:'Cadastro',exact:true}).click();
    await expect(page.getByLabel('Complemento',{exact:true})).toHaveValue('Rascunho de auditoria — não salvo');
    page.once('dialog',dialog=>dialog.accept());
    await page.getByRole('button',{name:'Cancelar',exact:true}).click();
    await page.getByLabel('Buscar estabelecimento').fill('sem-resultado-auditoria');
    await expect(page.getByRole('heading',{name:'Nenhum resultado para estes filtros'})).toBeVisible();
    await page.getByRole('button',{name:'Limpar filtros'}).click();
    await expect(page.getByRole('button',{name:'Editar dados',exact:true})).toHaveCount(data.businesses.length);
    await page.getByRole('link',{name:'Anúncios',exact:true}).click();
    await page.getByRole('button',{name:'Editar anúncio',exact:true}).first().click();
    await expect(page.getByLabel('Título *',{exact:true})).toHaveValue(data.advertisements[0].title);
    await page.getByRole('button',{name:'Cancelar',exact:true}).click();
    await page.getByRole('link',{name:'Cupons',exact:true}).click();
    await expect(page.getByRole('button',{name:'Novo cupom',exact:true})).toBeDisabled();
    for (const resource of ['businesses','users','invoices','advertisements']) expect((await context.request.get(`/api/backoffice/${resource}/`)).status()).toBe(403);
    const after = await (await context.request.get('/api/advertiser/portal/')).json();
    expect(after).toEqual(data);
    expect(errors).toEqual([]);
    await page.getByRole('button',{name:'Sair',exact:true}).click();
    await expect(page.getByRole('button',{name:'Entrar',exact:true})).toBeVisible();
    expect((await (await context.request.get('/api/auth/session/')).json()).is_authenticated).toBe(false);
    const result = {account:'sol.automotivo',at:new Date().toISOString(),sections:results,records:{businesses:data.businesses.length,advertisements:data.advertisements.length,coupons:data.coupons.length,invoices:data.invoices.length,subscriptions:data.subscriptions.length},draftProtection:true,freePlanCouponBlocked:true,staffAccessDenied:true,logout:true,dataUnchanged:true,errors};
    fs.writeFileSync(path.join(out,'production.json'),JSON.stringify(result,null,2));
    console.log(JSON.stringify(result));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error.message);process.exitCode=1;});
