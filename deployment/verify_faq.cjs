const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const fs=require('node:fs');
(async()=>{
 const b=await chromium.launch();const results=[];const out='output/backoffice-v2/faq';fs.mkdirSync(out,{recursive:true});
 try{
  const p=await b.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto('https://guiacomararaquara.com.br/');
  await p.getByRole('button',{name:'FAQ',exact:true}).click();
  const faq=p.getByRole('region',{name:'Perguntas frequentes'});
  await expect(faq.locator('details')).toHaveCount(12);
  await faq.getByLabel('Buscar no FAQ').fill('avaliacao');
  await expect(faq.locator('details')).toHaveCount(1);
  await faq.locator('summary').click();await expect(faq.locator('details')).toHaveAttribute('open','');
  await faq.getByLabel('Buscar no FAQ').fill('zzzzzz');await expect(faq).toContainText('Nenhuma pergunta encontrada');
  await faq.getByRole('button',{name:'Limpar busca'}).click();
  for(const width of [1440,768,390,320]){await p.setViewportSize({width,height:900});expect(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);}
  await faq.screenshot({path:out+'/public.png'});results.push({profile:'public',search:true,accordion:true,widths:[1440,768,390,320]});
  await p.setViewportSize({width:1440,height:960});
  for(const username of ['admin','backoffice','ti']){
   await p.goto('https://guiacomararaquara.com.br/backoffice/gestao/faq');
   await p.getByLabel('Usuario',{exact:true}).fill(username);await p.getByLabel('Senha',{exact:true}).fill(process.env.GCA_QA_PASSWORD);
   await p.getByRole('button',{name:'Entrar',exact:true}).click();
   await expect(faq.locator('details')).toHaveCount(username==='admin'?17:14);
   await expect(p.getByRole('button',{name:'Ajuda e FAQ',exact:true})).toBeVisible();
   await p.reload();await expect(faq.locator('details')).toHaveCount(username==='admin'?17:14);
   await faq.screenshot({path:out+'/'+username+'.png'});
   await p.getByRole('button',{name:'Sair da conta'}).click();results.push({profile:username,realLogin:true,refresh:true});
  }
  // UI-only advertiser fixture: no customer is created in the live database.
  await p.route('**/api/auth/session/',r=>r.fulfill({json:{is_authenticated:true,is_advertiser:true,is_backoffice:false,username:'faq-fixture',name:'Demonstração'}}));
  await p.route('**/api/advertiser/portal/',r=>r.fulfill({json:{advertiser:{id:0,name:'Demonstração',status:'active'},businesses:[],advertisements:[],coupons:[],subscriptions:[],invoices:[]}}));
  await p.goto('https://guiacomararaquara.com.br/area-do-anunciante/faq');
  await expect(faq.locator('details')).toHaveCount(13);
  await expect(p.getByRole('link',{name:'Ajuda e FAQ',exact:true})).toBeVisible();
  await faq.getByLabel('Buscar no FAQ').fill('resgate');expect(await faq.locator('details').count()).toBeGreaterThan(0);
  await p.setViewportSize({width:320,height:900});expect(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await faq.screenshot({path:out+'/advertiser-fixture.png'});
  results.push({profile:'advertiser',fixtureOnly:true,search:true,mobile:true});
  expect(errors).toEqual([]);fs.writeFileSync(out+'/verification.json',JSON.stringify({results,errors},null,2));console.log(JSON.stringify({results,errors}));
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exit(1)});
