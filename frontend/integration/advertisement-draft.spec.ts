import { test, expect } from '@playwright/test';

test('novo anúncio cria UUID, salva rascunho e retoma o conteúdo após recarregar', async ({ page }) => {
  test.setTimeout(120000);
  await page.request.get('/api/auth/csrf/');
  expect((await page.request.post('/api/auth/login/', { data: {
    username: 'portal-e2e-admin', password: 'local-e2e-password',
  } })).status()).toBe(200);
  const csrf = (await page.context().cookies()).find(c => c.name === 'csrftoken')!.value;
  const createdBusiness = await page.request.post('/api/backoffice/businesses/', {
    headers: {'X-CSRFToken': csrf}, data: {
      name: `Rascunho isolado ${Date.now()}`, street: 'Rua Teste', number: '10',
      phone_whatsapp: '16999991234', status: 'inactive', plan_type: 'paid',
    },
  });
  expect(createdBusiness.status()).toBe(201);
  const business = await createdBusiness.json();
  const starting = page.waitForResponse(r => r.url().endsWith('/api/backoffice/advertisements/iniciar/') && r.request().method() === 'POST');
  await page.goto('/backoffice/gestao/advertisements/novo');
  const response = await starting;
  expect(response.status()).toBe(201);
  const draft = await response.json();
  expect(draft.business).toBeNull();
  expect(draft.route_uuid).toMatch(/^[0-9a-f-]{36}$/);
  await page.locator('#manage-business').selectOption(String(business.id));
  await page.getByRole('button', {name:'Continuar', exact:true}).click();
  await page.locator('#manage-title').fill('Título preservado do rascunho');
  await page.locator('#manage-description').fill('Descrição preservada depois de recarregar.');
  await expect.poll(async () => {
    const saved = await (await page.request.get(`/api/backoffice/advertisements/${draft.id}/`)).json();
    return {title:saved.title, description:saved.description, status:saved.status};
  }).toEqual({title:'Título preservado do rascunho', description:'Descrição preservada depois de recarregar.', status:'draft'});
  await expect(page).toHaveURL(new RegExp(`novo=${draft.route_uuid}/estabelecimento=[0-9a-f-]{36}/`));
  await page.reload();
  await page.getByRole('button', {name:'Continuar', exact:true}).click();
  await expect(page.locator('#manage-title')).toHaveValue('Título preservado do rascunho');
  await expect(page.locator('#manage-description')).toHaveValue('Descrição preservada depois de recarregar.');
  await expect(page.locator('.advertisement-preview')).toBeVisible();
  expect((await page.request.get(`/api/businesses/${business.slug}/`)).status()).toBe(404);
});
