import {expect, test, Page} from '@playwright/test';

async function setup(page: Page, permission = 'default', failRegistration = false) {
  await page.addInitScript(({permission}) => {
    const subscription = {endpoint: 'https://push.example.com/test', toJSON: () => ({endpoint: 'https://push.example.com/test', keys: {p256dh:'key',auth:'auth'}}),
      unsubscribe: async () => {localStorage.removeItem('test-push');return true;}};
    const registration = {pushManager: {
      getSubscription: async () => localStorage.getItem('test-push') ? subscription : null,
      subscribe: async () => {localStorage.setItem('test-push','1');return subscription;},
    }};
    Object.defineProperty(window,'Notification',{configurable:true,value:{permission,requestPermission:async()=>{
      (window.Notification as any).permission=permission==='denied'?'denied':'granted';return (window.Notification as any).permission;
    }}});
    Object.defineProperty(window,'PushManager',{configurable:true,value:class {}});
    Object.defineProperty(navigator,'serviceWorker',{configurable:true,value:{
      getRegistration:async()=>registration, register:async()=>registration,ready:Promise.resolve(registration),
    }});
  },{permission});
  const writes: string[]=[];
  await page.route('**/api/**', async route => {
    const url = new URL(route.request().url()).pathname;
    const method=route.request().method();
    const reply=(body:any,status=200)=>route.fulfill({status,contentType:'application/json',body:JSON.stringify(body)});
    if(url.endsWith('/auth/session/')) return reply({is_authenticated:true,is_backoffice:true,is_superuser:true,username:'teste',name:'Teste'});
    if(url.endsWith('/auth/csrf/')) return reply({csrf:'set'});
    if(url.endsWith('/push/config/')) return reply({public_key:'BA'});
    if(url.endsWith('/push/subscription/')) {
      writes.push(method);
      if(method==='DELETE') return route.fulfill({status:204});
      return failRegistration ? reply({detail:'Não foi possível registrar este dispositivo.'},503) : reply({},201);
    }
    if(url.endsWith('/push/test/')) {writes.push('TEST');return reply({sent:true,detail:'Teste enviado. Confirme se a notificação apareceu no dispositivo.'});}
    return reply([]);
  });
  await page.goto('/backoffice');
  await page.getByRole('button',{name:'Notificações',exact:true}).click();
  return writes;
}

test('ativa, confirma no servidor após recarga, envia teste e desativa push', async ({page}) => {
  const writes=await setup(page);
  await page.getByRole('button',{name:'Ativar notificações neste dispositivo'}).click();
  await expect(page.getByRole('button',{name:'Enviar teste'})).toBeVisible();
  expect(writes).toContain('POST');
  await page.getByRole('button',{name:'Enviar teste'}).click();
  await expect(page.getByRole('status')).toContainText('Teste enviado');
  expect(writes).toContain('TEST');
  // The persisted browser permission is granted on the next document.
  await page.addInitScript(() => {Object.defineProperty(window.Notification,'permission',{value:'granted',configurable:true});});
  await page.reload();
  await page.getByRole('button',{name:'Notificações',exact:true}).click();
  await expect(page.getByRole('button',{name:'Enviar teste'})).toBeVisible();
  expect(writes.filter(x=>x==='POST').length).toBeGreaterThan(1);
  await page.getByRole('button',{name:'Desativar neste dispositivo'}).click();
  await expect(page.getByRole('status')).toContainText('desativadas');
  expect(writes).toContain('DELETE');
  await expect(page.getByRole('button',{name:'Ativar notificações neste dispositivo'})).toBeVisible();
});

test('não declara push ativo quando o servidor recusa a inscrição', async ({page}) => {
  await setup(page,'default',true);
  await page.getByRole('button',{name:'Ativar notificações neste dispositivo'}).click();
  await expect(page.getByRole('alert')).toContainText('Não foi possível registrar');
  await expect(page.getByRole('button',{name:'Enviar teste'})).toHaveCount(0);
});

test('permissão bloqueada explica como liberar sem gravar inscrição', async ({page}) => {
  const writes=await setup(page,'denied');
  await page.getByRole('button',{name:'Ativar notificações neste dispositivo'}).click();
  await expect(page.getByRole('alert')).toContainText('bloqueadas');
  expect(writes).toEqual([]);
});

test('falha do provedor aparece mesmo com o push ativado',async({page})=>{
  await setup(page);
  await page.getByRole('button',{name:'Ativar notificações neste dispositivo'}).click();
  await expect(page.getByRole('button',{name:'Enviar teste'})).toBeVisible();
  await page.route('**/api/backoffice/push/test/',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Serviço temporariamente indisponível.'})}));
  await page.getByRole('button',{name:'Enviar teste'}).click();
  await expect(page.getByRole('alert')).toContainText('temporariamente indisponível');
});

test('falha ao marcar notificações é informada e mantém lista',async({page})=>{
  await setup(page);
  await page.route('**/api/backoffice/notifications/',route=>route.fulfill({json:[{id:1,title:'Avaliação',message:'Teste',url:'/backoffice/gestao/reviews/1',is_read:false,created_at:new Date().toISOString()}]}));
  await page.route('**/api/backoffice/notifications/read-all/',route=>route.fulfill({status:500,json:{detail:'Falha ao salvar leitura.'}}));
  await page.reload();
  await page.getByRole('button',{name:'Notificações',exact:true}).click();
  await page.getByRole('button',{name:'Marcar todas'}).click();
  await expect(page.getByRole('alert')).toContainText('Falha ao salvar leitura');
  await expect(page.getByText('1 não lida(s)',{exact:true})).toBeVisible();
});
