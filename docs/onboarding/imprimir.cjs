const {chromium}=require('../../frontend/node_modules/@playwright/test');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage();
  await page.goto(pathToFileURL(path.join(__dirname,'manual-operacao.html')).href);
  await page.evaluate(()=>document.fonts.ready);
  const layout=await page.locator('.page').evaluateAll(pages=>pages.map((p,i)=>({page:i+1,contentBottom:p.querySelector('.content').getBoundingClientRect().bottom-p.getBoundingClientRect().top,footerTop:p.querySelector('.footer').getBoundingClientRect().top-p.getBoundingClientRect().top,imagesLoaded:[...p.querySelectorAll('img')].every(img=>img.complete&&img.naturalWidth>0)})));
  const errors=layout.filter(p=>p.contentBottom>p.footerTop-10||!p.imagesLoaded);
  if(errors.length)throw Error('Layout needs correction: '+JSON.stringify(errors));
  await page.pdf({path:path.join(__dirname,'Guia-Comercial-Araraquara-Manual-de-Operacao.pdf'),format:'A4',printBackground:true,preferCSSPageSize:true,tagged:true,outline:true});
  for(const i of [0,3,10,19])await page.locator('.page').nth(i).screenshot({path:path.join(__dirname,'assets',`pagina-${i+1}.png`)});
  fs.writeFileSync(path.join(__dirname,'validacao-layout.json'),JSON.stringify(layout,null,2));
  console.log(JSON.stringify({pages:layout.length,layout:'verified',pdf:'Guia-Comercial-Araraquara-Manual-de-Operacao.pdf'}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e.message);process.exit(1)});
