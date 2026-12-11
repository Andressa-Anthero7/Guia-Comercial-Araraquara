import { expect, test, Page } from '@playwright/test';
import { resources } from '../src/management/resources';

const prefix = process.env.GCA_AUDIT_PREFIX || `qa-${Date.now()}`;
const production = !!process.env.GCA_AUDIT_ORIGIN;
const records: Record<string, any> = {};

async function fields(page: Page, values: Record<string, any>) {
  for (const [key, value] of Object.entries(values)) {
    const advertisement = page.url().includes('/gestao/advertisements/');
    if (advertisement && key === 'ends_at') await page.locator('#advertisement-indefinite').uncheck();
    const control = page.locator(advertisement && key === 'status' ? '#advertisement-status' : `#manage-${key}`);
    await expect(control).toBeVisible();
    const tag = await control.evaluate(el => el.tagName);
    if (typeof value === 'boolean') await control.setChecked(value);
    else if (tag === 'SELECT') {
      const selected = Array.isArray(value) ? value.map(String) : [String(value)];
      const available = await control.locator('option').evaluateAll(options => options.map(option => (option as HTMLOptionElement).value));
      for (const option of selected) expect(available, `Opção inválida em ${key}: ${option}`).toContain(option);
      await control.selectOption(selected);
    }
    else await control.fill(String(value));
  }
}

async function save(page: Page, resource: string, method: string) {
  const pending = page.waitForResponse(r => r.url().includes(`/api/backoffice/${resource}/`) && r.request().method() === method, { timeout: 30000 });
  await page.getByRole('button', { name: resource === 'advertisements' ? 'Salvar anúncio' : 'Salvar cadastro', exact: true }).click();
  const response = await pending;
  expect(response.status(), await response.text()).toBe(method === 'POST' ? 201 : 200);
  const record = await response.json();
  await expect(page.getByRole('status')).toContainText('Cadastro salvo com sucesso.');
  return record;
}

async function verify(page: Page, resource: string, record: any, values: Record<string, any>) {
  const lookup = resource === 'businesses' ? record.slug : record.id;
  const openEditor = async () => {
    await expect(page.getByRole('button', { name: resource === 'advertisements' ? 'Salvar anúncio' : 'Salvar cadastro', exact: true })).toBeVisible({timeout: 15000});
  };
  await page.goto(`/backoffice/gestao/${resource}/${lookup}`);
  await openEditor();
  await page.reload();
  await openEditor();
  for (const [key, value] of Object.entries(values)) {
    if (key === 'password') continue;
    if (resource === 'advertisements' && key === 'business') {
      expect(record.business).toBe(value);
      continue;
    }
    if (resource === 'advertisements' && key === 'ends_at') await page.locator('#advertisement-indefinite').uncheck();
    const control = page.locator(resource === 'advertisements' && key === 'status' ? '#advertisement-status' : `#manage-${key}`);
    if (typeof value === 'boolean') {
      if (value) await expect(control).toBeChecked();
      else await expect(control).not.toBeChecked();
    } else if (Array.isArray(value)) await expect(control).toHaveValues(value.map(String));
    else if (['price', 'agreed_price', 'amount', 'discount', 'late_fee'].includes(key))
      expect(Number(await control.inputValue())).toBe(Number(value));
    else await expect(control).toHaveValue(String(value));
  }
  const result = await page.request.get(`/api/backoffice/${resource}/${lookup}/`);
  expect(result.status()).toBe(200);
  return result.json();
}

test(`cadastro e edição persistem nos ${production ? 11 : 12} módulos com API real`, async ({ page }) => {
  test.setTimeout(600000);
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route(/google-analytics|googletagmanager|connect\.facebook|facebook\.com\/tr/, route => route.abort());
  await page.goto('/backoffice');
  await page.getByLabel('Usuario', { exact: true }).fill(process.env.GCA_AUDIT_USER || 'portal-e2e-admin');
  await page.getByLabel('Senha', { exact: true }).fill(process.env.GCA_AUDIT_PASSWORD || 'local-e2e-password');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sair da conta', exact: true })).toBeVisible();

  const scenarios = [
    ['categories', () => ({name: `${prefix}-categoria`, description: 'Categoria de teste', is_active: false, order: 91}),
      () => ({description: 'Categoria revisada', icon: 'Briefcase', order: 92})],
    ['businesses', () => ({name: `${prefix}-empresa`, category: records.categories.slug, status: 'inactive', description: 'Descrição de teste', services_products: 'Serviço de teste', plan_type: 'paid', street: 'Rua de teste', number: '123', phone_whatsapp: '5516999990000', phone: '1633330000', neighborhood: 'Centro', complement: 'Sala 1', opening_hours: '08h às 18h'}),
      () => ({description: 'Descrição revisada', services_products: 'Serviço revisado', complement: 'Sala 2', number: '124', phone: '1633330001'})],
    ['users', () => ({username: `${prefix}-usuario`, first_name: 'Teste', last_name: 'Cadastro', password: 'Cadastro-QA!73926', is_active: true, is_staff: false}),
      () => ({first_name: 'Teste revisado', last_name: 'Edição', password: 'Edicao-QA!73926'})],
    ['advertisers', () => ({name: `${prefix}-anunciante`, contact_name: 'Responsável de teste', phone: '16999990000', businesses: [records.businesses.id], user: records.users.id, status: 'active', notes: 'Cadastro isolado'}),
      () => ({contact_name: 'Responsável revisado', notes: 'Observação revisada', phone: '16999990001'})],
    ['plans', () => ({name: `${prefix}-plano`, description: 'Plano de teste', price: '99.90', max_ads: 5, max_images: 5, is_active: false}),
      () => ({description: 'Plano revisado', price: '129.90', billing_cycle: 'quarterly', max_ads: 4})],
    ['advertisements', () => ({business: records.businesses.id, title: `${prefix}-anuncio`, description: 'Anúncio de teste', short_description: 'Chamada de teste', status: 'draft', call_to_action: 'Saiba mais', starts_at: '2030-01-01', ends_at: '2030-02-01'}),
      () => ({description: 'Anúncio revisado', short_description: 'Chamada revisada', status: production ? 'paused' : 'review', call_to_action: 'Ver oferta'})],
    ['coupons', () => ({business: records.businesses.slug, title: `${prefix}-cupom`, discount_code: `QA${Date.now()}`, description: 'Cupom de teste', starts_at: '2030-01-01', expires_at: '2030-02-01', is_active: false}),
      () => ({description: 'Cupom revisado', expires_at: '2030-03-01'})],
    ['events', () => ({title: `${prefix}-evento`, location: 'Local de teste', description: 'Evento de teste', schedule_text: 'Janeiro de 2030', starts_at: '2030-01-10T10:00', ends_at: '2030-01-10T12:00', is_published: false}),
      () => ({location: 'Local revisado', description: 'Evento revisado', starts_at: '2030-01-11T11:00', ends_at: '2030-01-11T13:00'})],
    ['useful-numbers', () => ({name: `${prefix}-telefone`, phone: '1633330000', description: 'Telefone de teste', is_active: false}),
      () => ({phone: '1633330001', description: 'Telefone revisado', category: 'emergency', order: 93})],
    ['reviews', () => ({business: records.businesses.id, author_name: `${prefix}-avaliacao`, rating: '4', comment: 'Avaliação de teste', is_approved: false}),
      () => ({rating: '5', comment: 'Avaliação revisada'})],
    ['subscriptions', () => ({advertiser: records.advertisers.id, business: records.businesses.id, advertisement: records.advertisements.id, plan: records.plans.id, start_date: '2030-01-01', next_due_date: '2030-02-01', agreed_price: '99.90', status: 'pending', auto_renew: false, notes: `${prefix}-contrato`}),
      () => ({agreed_price: '119.90', next_due_date: '2030-03-01', end_date: '2030-12-31', notes: `${prefix}-contrato-revisado`})],
    ['invoices', () => ({subscription: records.subscriptions.id, description: `${prefix}-fatura`, reference_month: '2030-02-01', due_date: '2030-02-10', amount: '99.90', discount: '10.00', late_fee: '2.00'}),
      () => ({amount: '119.90', discount: '20.00', late_fee: '3.00', due_date: '2030-02-15', notes: 'Fatura revisada'})],
  ] as const;

  for (const [key, create, edit] of scenarios) {
    // Review creation broadcasts push notifications. Exercise it only in the disposable API.
    if (production && key === 'reviews') continue;
    await test.step(`${key}: criar, reler, editar e recarregar`, async () => {
      const resource = resources.find(r => r.key === key)!;
      const original = create();
      if (key === 'advertisements' || key === 'events') {
        // These creation screens are now multi-step wizards. Verify their API
        // creation here and their full edit/reload contract below; dedicated
        // wizard tests exercise creation through the browser.
        await page.request.get('/api/auth/csrf/');
        const token = (await page.context().cookies()).find(c => c.name === 'csrftoken')!.value;
        const response = await page.request.post(`/api/backoffice/${key}/`, { headers: {'X-CSRFToken': token}, data: original });
        expect(response.status(), await response.text()).toBe(201);
        records[key] = await response.json();
      } else {
        await page.goto(`/backoffice/gestao/${key}`);
        await page.getByRole('button', { name: new RegExp(`Nov[oa] ${resource.singular}$`) }).click();
        await fields(page, original);
        records[key] = await save(page, key, 'POST');
      }
      await verify(page, key, records[key], original);
      const changes = edit();
      await fields(page, changes);
      records[key] = await save(page, key, 'PATCH');
      const saved = await verify(page, key, records[key], {...original, ...changes});
      if (key === 'invoices') expect(saved.total).toBe('102.90');
      console.log(JSON.stringify({module: key, create: 'passed', edit: 'passed', persisted: true, production}));
    });
  }

  await test.step('baixa e reabertura de cobrança; cancelamento de assinatura; desativação de acesso', async () => {
    await fields(page, {status: 'paid', paid_at: '2030-02-15', payment_method: 'pix'});
    records.invoices = await save(page, 'invoices', 'PATCH');
    await verify(page, 'invoices', records.invoices, {status: 'paid', paid_at: '2030-02-15', payment_method: 'pix'});
    await fields(page, {status: 'open', paid_at: '', payment_method: ''});
    records.invoices = await save(page, 'invoices', 'PATCH');
    await verify(page, 'invoices', records.invoices, {status: 'open', paid_at: '', payment_method: ''});
    await verify(page, 'subscriptions', records.subscriptions, {});
    await fields(page, {status: 'cancelled'});
    records.subscriptions = await save(page, 'subscriptions', 'PATCH');
    await verify(page, 'subscriptions', records.subscriptions, {status: 'cancelled'});
    await verify(page, 'users', records.users, {});
    await fields(page, {is_active: false});
    records.users = await save(page, 'users', 'PATCH');
    await verify(page, 'users', records.users, {is_active: false});
  });
  await page.getByRole('button', { name: 'Sair da conta', exact: true }).click();
  expect(errors).toEqual([]);
});
