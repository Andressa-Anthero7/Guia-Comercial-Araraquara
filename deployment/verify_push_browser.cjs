// Real Chrome profile, real PushManager and provider delivery. No synthetic push.
const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const output = path.resolve('output/backoffice-v2/push-reviews-2.3.3/browser-push');
if (!process.env.GCA_AUDIT_USER?.startsWith('qa-')) throw Error('Isolated audit account required');
fs.mkdirSync(output,{recursive:true});
(async()=>{
  const evidence={at:new Date().toISOString(),browser:'Chrome',registered:false,providerAccepted:false,notificationDisplayed:false};
  let context;
  try {
    context=await chromium.launchPersistentContext(path.join(output,'profile'),{
      channel:'chrome',headless:true,permissions:['notifications'],ignoreDefaultArgs:['--disable-background-networking'],
    });
    const page=await context.newPage();
    await page.goto('https://guiacomararaquara.com.br/backoffice/');
    await page.getByLabel('Usuario',{exact:true}).fill(process.env.GCA_AUDIT_USER);
    await page.getByLabel('Senha',{exact:true}).fill(process.env.GCA_AUDIT_PASSWORD);
    await page.getByRole('button',{name:'Entrar',exact:true}).click();
    await page.getByRole('button',{name:'Notificações',exact:true}).click();
    await page.getByRole('button',{name:'Ativar notificações neste dispositivo'}).click();
    await expect(page.getByRole('button',{name:'Enviar teste'})).toBeVisible({timeout:60000});
    evidence.registered=true;
    const response=page.waitForResponse(r=>r.url().endsWith('/api/backoffice/push/test/')&&r.request().method()==='POST');
    await page.getByRole('button',{name:'Enviar teste'}).click();
    const result=await response;
    evidence.providerAccepted=result.status()===200;
    expect(result.status(),await result.text()).toBe(200);
    await expect.poll(async()=>page.evaluate(async()=>{
      const registration=await navigator.serviceWorker.ready;
      return (await registration.getNotifications({tag:'gca-push-test'})).length;
    }),{timeout:30000}).toBeGreaterThan(0);
    evidence.notificationDisplayed=true;
    await page.getByRole('button',{name:'Desativar neste dispositivo'}).click();
    await expect(page.getByRole('status')).toContainText('desativadas');
    evidence.disabled=true;
  } catch(error) {
    evidence.error=error.message;
    process.exitCode=1;
  } finally {
    if(context) await context.close();
    fs.writeFileSync(path.join(output,'result.json'),JSON.stringify(evidence,null,2));
    console.log(JSON.stringify(evidence));
  }
})();
