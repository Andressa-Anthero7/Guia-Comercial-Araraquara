const {chromium} = require('../frontend/node_modules/@playwright/test');
const fs = require('fs');

(async () => {
  const browser = await chromium.launch({headless:true});
  let context, record;
  const title = 'GCA QA Upload Evento ' + Date.now();
  const result = {};
  try {
    context = await browser.newContext();
    await context.addCookies([{name:'sessionid',value:process.env.GCA_VERIFY_SESSION,domain:'guiacomararaquara.com.br',path:'/',secure:true,httpOnly:true,sameSite:'Lax'}]);
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('https://guiacomararaquara.com.br/backoffice/gestao/events',{waitUntil:'domcontentloaded'});
    await page.getByRole('button',{name:'Novo evento',exact:true}).click({timeout:30000});
    await page.getByLabel('Título',{exact:true}).fill(title);
    await page.getByLabel('Nome do local (ex.: Bazuah Café)',{exact:true}).fill('Local de validação');
    await page.getByLabel('Descrição',{exact:true}).fill('Rascunho temporário para validar upload.');
    await page.getByLabel('Publicado',{exact:true}).uncheck();
    const url = await page.evaluate(() => {
      const canvas=document.createElement('canvas'); canvas.width=canvas.height=30;
      canvas.getContext('2d').fillRect(0,0,30,30);
      return canvas.toDataURL('image/png');
    });
    const image={name:'evento-validacao.png',mimeType:'image/png',buffer:Buffer.from(url.split(',')[1],'base64')};
    await page.locator('.mg-image-input input[type="file"]').first().setInputFiles(image);
    for(let index=0; index<3; index++){
      await page.getByRole('button',{name:'Adicionar imagem',exact:true}).click();
      await page.locator('#manage-gallery_images input[type="file"]').nth(index).setInputFiles(image);
    }
    if(!await page.getByRole('button',{name:'Adicionar imagem',exact:true}).isDisabled())throw Error('Gallery limit not enforced');
    const created = page.waitForResponse(response=>response.url().endsWith('/api/backoffice/events/') && response.request().method()==='POST');
    await page.getByRole('button',{name:'Salvar cadastro',exact:true}).click();
    const response = await created;
    record = await response.json();
    if(response.status()!==201 || record.title!==title || record.is_published!==false)throw Error('Draft creation failed');
    result.created_status=response.status();
    result.gallery_count=record.gallery_images.length;
    for(const url of [record.image_url,...record.gallery_images]){
      const response=await context.request.get(url);
      if(response.status()!==200 || !response.headers()['content-type'].startsWith('image/'))throw Error('Uploaded image unavailable');
    }
    const publicPage=await browser.newContext();
    const hidden=await publicPage.request.get(`https://guiacomararaquara.com.br/api/events/${record.id}/`);
    if(hidden.status()!==404)throw Error('Draft exposed publicly');
    await publicPage.close();
    const loaded=await context.request.get(`https://guiacomararaquara.com.br/api/backoffice/events/${record.id}/`);
    const data=await loaded.json();
    if(data.gallery_images.length!==3 || data.image_url.startsWith('data:'))throw Error('Stored images failed');
    result.persisted_images=true;
    result.draft_private=true;
    result.errors=errors;
    if(errors.length)throw Error(JSON.stringify(errors));
  } finally {
    if(record && record.id && record.title===title){
      const cookies=await context.cookies();
      const csrf=cookies.find(cookie=>cookie.name==='csrftoken');
      const response=await context.request.delete(`https://guiacomararaquara.com.br/api/backoffice/events/${record.id}/`,{headers:{'X-CSRFToken':csrf.value,'Origin':'https://guiacomararaquara.com.br'}});
      if(response.status()!==204)throw Error('Failed to remove test draft: '+record.id);
      result.test_draft_removed=true;
    }
    await browser.close();
  }
  fs.writeFileSync('docs/records/2026-10-13-event-uploads/browser.json',JSON.stringify(result,null,2));
  console.log(JSON.stringify(result));
})().catch(error=>{console.error(error);process.exit(1);});
