const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const fs=require('node:fs');
const origin=process.env.GCA_LAYOUT_ORIGIN||'http://127.0.0.1:3010';
const local=origin.includes('127.0.0.1');
const output='output/backoffice-v2/paid-landings';
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser=await chromium.launch();
 const context=await browser.newContext();
 const page=await context.newPage();
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 try {
  await page.route('**/api/**',async route=>{
   const req=route.request(),url=new URL(req.url());
   if(!url.pathname.startsWith('/api/'))return route.fallback();
   if(req.method()==='POST'&&url.pathname.endsWith('/events/'))return route.fulfill({status:204});
   if(!local)return route.fallback();
   const response=await context.request.get('https://guiacomararaquara.com.br'+url.pathname+url.search);
   await route.fulfill({response});
  });
  const checks=[];
  for(const [slug,name] of [['barbearia-alcantara','Alcântara Barbearia'],['m-espetinhos','M Espetinhos']]){
   const url=local?`${origin}/?subdomain=${slug}`:`https://${slug}.guiacomararaquara.com.br/`;
   for(const width of [1440,390,320]){
    await page.setViewportSize({width,height:950});
    await page.goto(url,{waitUntil:'domcontentloaded'});
    await expect(page.getByRole('heading',{name,exact:true,level:1})).toBeVisible({timeout:30000});
    await expect(page.getByRole('link',{name:'Falar no WhatsApp',exact:true})).toBeInViewport();
    const floating=page.getByRole('link',{name:`Falar com ${name} no WhatsApp`,exact:true});
    await expect(floating).toBeInViewport();
    await expect(floating).toHaveAttribute('href',await page.getByRole('link',{name:'Falar no WhatsApp',exact:true}).getAttribute('href'));
    await expect.poll(()=>page.locator('.premium-hero-image>img').evaluate(img=>img.naturalWidth)).toBeGreaterThan(0);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await page.screenshot({path:`${output}/${local?'local':'production'}-${slug}-${width}.png`,fullPage:true});
    await page.getByRole('link',{name:'Conheça nossa empresa'}).click();
    await expect(page.getByRole('region',{name:'Sobre a empresa'})).toBeInViewport();
    await expect(floating).toBeInViewport();
    checks.push({url,width,coverLoaded:true,contactVisible:true,floatingWhatsapp:true,overflow:false});
    await page.waitForLoadState('networkidle');
   }
  }
  expect(errors).toEqual([]);
  const result={checks,errors};fs.writeFileSync(`${output}/${local?'local':'production'}.json`,JSON.stringify(result,null,2));console.log(JSON.stringify(result));
 }finally{await page.unrouteAll({behavior:'wait'});await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
