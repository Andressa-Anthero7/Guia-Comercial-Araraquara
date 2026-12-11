import {expect, test} from '@playwright/test';
const production = !!process.env.GCA_AUDIT_ORIGIN;
const prefix = process.env.GCA_AUDIT_PREFIX || `qa-reviews-${Date.now()}`;

test('avaliações: cadastro, edição, moderação, exclusão, notificações e indicadores da visão geral', async ({page}) => {
  test.setTimeout(180000);
  await page.goto('/backoffice');
  await page.getByLabel('Usuario', {exact: true}).fill(process.env.GCA_AUDIT_USER || 'portal-e2e-admin');
  await page.getByLabel('Senha', {exact: true}).fill(process.env.GCA_AUDIT_PASSWORD || 'local-e2e-password');
  await page.getByRole('button', {name: 'Entrar', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Sair da conta', exact: true})).toBeVisible();
  const create = async (resource: string, data: any) => {
    await page.request.get('/api/auth/csrf/');
    const csrf = (await page.context().cookies()).find(c => c.name === 'csrftoken')!.value;
    const response = await page.request.post(`/api/backoffice/${resource}/`, {headers: {'X-CSRFToken': csrf, Referer: page.url()}, data});
    expect(response.status(), await response.text()).toBe(201);
    return response.json();
  };
  const business = await create('businesses', {name: prefix+'-empresa', street: 'Rua Teste', number: '1', phone_whatsapp: '5516999990000', status: production ? 'inactive' : 'active', plan_type: 'paid'});
  const hidden = await create('businesses', {name: prefix+'-oculta', street: 'Rua Teste', number: '2', phone_whatsapp: '5516999990000', status: production ? 'inactive' : 'active'});
  await create('advertisements', {business: hidden.id, title: prefix+'-anuncio', description: 'Teste', status: 'paused', is_primary: true});
  const owner = await create('advertisers', {name: prefix+'-responsavel', businesses: [business.id]});
  const plan = await create('plans', {name: prefix+'-plano', price: '100.00', is_active: false});
  const contract = await create('subscriptions', {advertiser: owner.id, business: business.id, plan: plan.id, start_date: '2020-01-01', next_due_date: '2030-01-01', agreed_price: '100.00', status: 'pending', auto_renew: false});
  for (const [suffix, status, due_date, amount] of [
    ['aberta','open','2030-01-01','100.00'], ['atrasada','open','2020-01-01','200.00'],
    ['vencida','overdue','2030-01-01','300.00'], ['paga','paid','2020-01-01','400.00'],
    ['cancelada','cancelled','2020-01-01','500.00'],
  ]) await create('invoices', {subscription: contract.id, description: prefix+'-'+suffix, reference_month: due_date, due_date, amount,
      status, ...(status==='paid' ? {paid_at: '2020-01-01', payment_method: 'pix'} : {})});

  await page.goto('/backoffice/gestao/reviews');
  await page.getByRole('button', {name: 'Nova avaliação', exact: true}).click();
  await page.locator('#manage-business').selectOption(String(business.id));
  await page.locator('#manage-author_name').fill(prefix+'-avaliacao');
  await page.locator('#manage-comment').fill('Comentário para validação');
  await page.locator('#manage-rating').selectOption('4');
  const createResponse = page.waitForResponse(r=>r.url().endsWith('/api/backoffice/reviews/') && r.request().method()==='POST');
  await page.getByRole('button', {name:'Salvar cadastro', exact:true}).click();
  const response = await createResponse;
  expect(response.status()).toBe(201);
  const review = await response.json();
  await expect(page.getByRole('status')).toContainText('Cadastro salvo');
  const publicReviews = async () => (await (await page.request.get('/api/reviews/')).json()).filter((r:any)=>r.id===review.id);
  expect(await publicReviews()).toHaveLength(0);

  // The bell must navigate straight to the newly created review.
  await page.reload();
  await page.getByRole('button',{name:'Notificações',exact:true}).click();
  const notification = page.getByRole('button').filter({hasText: `${prefix}-avaliacao avaliou`});
  await expect(notification).toBeVisible({timeout:15000});
  await notification.click();
  await expect(page).toHaveURL(new RegExp(`/reviews/${review.id}$`));
  await expect(page.locator('#manage-comment')).toHaveValue('Comentário para validação', {timeout:15000});
  const notifications = await (await page.request.get('/api/backoffice/notifications/')).json();
  expect(notifications.find((n:any)=>n.url.endsWith(`/reviews/${review.id}`)).is_read).toBe(true);
  await page.locator('#manage-comment').fill('Comentário revisado');
  await page.locator('#manage-rating').selectOption('5');
  await page.getByRole('checkbox',{name:'Aprovada para publicação'}).check();
  await page.getByRole('button',{name:'Salvar cadastro',exact:true}).click();
  await expect(page.getByRole('status')).toContainText('Cadastro salvo');
  expect(await publicReviews()).toHaveLength(production ? 0 : 1);
  const savedBusiness = await (await page.request.get(`/api/backoffice/businesses/${business.slug}/`)).json();
  expect(savedBusiness.rating).toBe(5);
  expect(savedBusiness.reviews_count).toBe(1);
  await page.goto(`/backoffice/gestao/reviews/${review.id}`);
  await expect(page.locator('#manage-comment')).toHaveValue('Comentário revisado',{timeout:15000});
  await page.getByRole('checkbox',{name:'Aprovada para publicação'}).uncheck();
  await page.getByRole('button',{name:'Salvar cadastro',exact:true}).click();
  await expect(page.getByRole('status')).toContainText('Cadastro salvo');
  expect(await publicReviews()).toHaveLength(0);

  const get = async (resource:string) => (await (await page.request.get(`/api/backoffice/${resource}/`)).json());
  const businesses = await get('businesses');
  const invoices = await get('invoices');
  const reviews = await get('reviews');
  const ads = await get('advertisements');
  const catalog = await (await page.request.get('/api/businesses/')).json();
  if (!production) expect(businesses.filter((b:any)=>b.status==='active').length).toBeGreaterThan(catalog.length);
  const today = await page.evaluate(() => {const d=new Date(); return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;});
  const open = invoices.filter((i:any)=>['open','overdue'].includes(i.status));
  const overdue = invoices.filter((i:any)=>i.status==='overdue'||i.status==='open'&&i.due_date<today);
  const money = (rows:any[]) => rows.reduce((n,i)=>n+Number(i.total),0).toLocaleString('pt-BR',{style:'currency',currency:'BRL'}).replace(/\s/g,' ');
  await page.goto('/backoffice');
  const card = (label:string)=>page.locator('.mg-stat').filter({hasText:label});
  await expect(card('Empresas publicadas').locator('strong')).toHaveText(String(catalog.length),{timeout:15000});
  await expect(card('Empresas pagas').locator('strong')).toHaveText(String(businesses.filter((b:any)=>b.plan_type==='paid').length));
  await expect(card('A receber').locator('strong')).toHaveText(money(open));
  await expect(card('Em atraso').locator('strong')).toHaveText(money(overdue));
  const tasks = [
    ['Cadastros aguardando aprovação', businesses.filter((b:any)=>b.status==='pending').length,'businesses'],
    ['Avaliações para moderar',reviews.filter((r:any)=>!r.is_approved).length,'reviews'],
    ['Anúncios em revisão',ads.filter((a:any)=>a.status==='review').length,'advertisements'],
    ['Cobranças vencidas',overdue.length,'invoices'],
  ];
  for (const [label,count] of tasks) await expect(page.locator('.mg-task').filter({hasText:String(label)}).locator('strong')).toHaveText(String(count));
  await page.getByRole('button',{name:'Atualizar visão geral'}).click();
  await expect(card('A receber').locator('strong')).toHaveText(money(open),{timeout:15000});
  for (const [label, , route] of tasks) {
    await page.locator('.mg-task').filter({hasText:String(label)}).click();
    await expect(page).toHaveURL(new RegExp(`/gestao/${route}$`));
    await page.getByRole('navigation').getByRole('button',{name:'Visão geral',exact:true}).click();
  }
  for (const [label,route] of [['Empresas publicadas','businesses'],['Empresas pagas','businesses'],['A receber','invoices'],['Em atraso','invoices']]) {
    await card(label).click();
    await expect(page).toHaveURL(new RegExp(`/gestao/${route}$`));
    await page.getByRole('navigation').getByRole('button',{name:'Visão geral',exact:true}).click();
  }
  for (const [label,route] of [['Novo anunciante','onboarding'],['Liberar uma empresa','businesses'],['Criar cobrança','invoices/novo']]) {
    await page.getByRole('button',{name:new RegExp(label)}).click();
    await expect(page).toHaveURL(new RegExp(`/gestao/${route}$`));
    await page.getByRole('navigation').getByRole('button',{name:'Visão geral',exact:true}).click();
  }
  await page.goto('/backoffice/gestao/reviews');
  await page.getByRole('textbox',{name:'Pesquisar cadastros'}).fill(prefix+'-avaliacao');
  await page.getByRole('row').filter({hasText: prefix+'-avaliacao'}).getByRole('button',{name:'Excluir',exact:true}).click();
  await page.getByRole('button',{name:'Excluir definitivamente'}).click();
  await expect(page.getByRole('status')).toHaveText('Cadastro excluído.');
  expect((await page.request.get(`/api/backoffice/reviews/${review.id}/`)).status()).toBe(404);
  console.log(JSON.stringify({reviews:'passed',dashboard:'passed',notifications:'passed',production}));
});
