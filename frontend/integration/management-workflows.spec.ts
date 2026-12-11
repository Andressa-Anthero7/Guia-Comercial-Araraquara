import { expect, test, Page } from '@playwright/test';
import path from 'node:path';

test.use({actionTimeout: 15000});

async function login(page: Page) {
  await page.request.get('/api/auth/csrf/');
  expect((await page.request.post('/api/auth/login/', {data: {
    username: 'portal-e2e-admin', password: 'local-e2e-password',
  }})).status()).toBe(200);
  await page.goto('/backoffice');
  await expect(page.getByRole('button', {name: 'Sair da conta', exact: true})).toBeVisible();
}

async function save(page: Page, resource: string) {
  const pending = page.waitForResponse(r => r.url().includes(`/api/backoffice/${resource}/`) && r.request().method() === 'PATCH');
  await page.getByRole('button', {name: resource === 'advertisements' ? 'Salvar anúncio' : 'Salvar cadastro', exact: true}).click();
  const response = await pending;
  expect(response.status(), await response.text()).toBe(200);
  await expect(page.getByRole('status')).toContainText('Cadastro salvo com sucesso.');
  return response.json();
}

for (const paid of [false, true]) {
  test(`cadastro guiado ${paid ? 'pago com contrato' : 'gratuito'}, imagens e edição posterior`, async ({page}) => {
    test.setTimeout(180000);
    await login(page);
    const prefix = `wizard-${paid}-${Date.now()}`;
    if (paid) {
      await page.request.get('/api/auth/csrf/');
      const token = (await page.context().cookies()).find(c => c.name === 'csrftoken')!.value;
      const response = await page.request.post('/api/backoffice/plans/', {
        headers: {'X-CSRFToken': token}, data: {name: prefix, price: '89.90', plan_type: 'paid', max_images: 5, includes_custom_page: true, is_active: true},
      });
      expect(response.status()).toBe(201);
    }
    await page.goto('/backoffice/gestao/onboarding');
    await page.getByPlaceholder('Nome ou razao social', {exact: true}).fill(prefix + '-anunciante');
    await page.getByPlaceholder('Responsavel', {exact: true}).fill('Responsável do teste');
    await page.getByPlaceholder('Telefone/WhatsApp', {exact: true}).fill('16999990000');
    await page.getByRole('button', {name: 'Continuar', exact: true}).click();
    await page.getByPlaceholder('Nome fantasia', {exact: true}).fill(prefix + '-empresa');
    await page.getByPlaceholder('Rua', {exact: true}).fill('Rua de teste');
    await page.getByPlaceholder('Numero', {exact: true}).fill('123');
    await page.getByPlaceholder('WhatsApp do estabelecimento', {exact: true}).fill('16999990000');
    await page.getByRole('button', {name: 'Continuar', exact: true}).click();
    if (paid) await page.getByLabel('Plano do anuncio').selectOption({label: `${prefix} - R$ 89.90`});
    await page.getByPlaceholder('Descricao completa', {exact: true}).fill('Descrição integral cadastrada pelo assistente.');
    await page.locator('input[type=file]').setInputFiles(path.resolve('public/anuncios/espetinhos.jpeg'));
    await expect(page.locator('form img')).toHaveCount(1);
    await page.getByRole('button', {name: 'Continuar', exact: true}).click();
    if (paid) await page.getByPlaceholder('ex.: pizzaria-do-joao').fill(prefix);
    await page.locator('select').filter({has: page.locator('option[value="draft"]')}).selectOption('draft');
    await page.getByLabel('Renovacao automatica').uncheck();
    const created = page.waitForResponse(r => r.url().endsWith('/api/backoffice/businesses/') && r.request().method() === 'POST');
    await page.getByRole('button', {name: 'Concluir cadastro', exact: true}).click();
    const response = await created;
    expect(response.status(), await response.text()).toBe(201);
    const business = await response.json();
    await expect(page.getByRole('heading', {name: 'Estabelecimentos', exact: true})).toBeVisible();
    const ads = await (await page.request.get('/api/backoffice/advertisements/')).json();
    const ad = ads.find((a: any) => a.business === business.id);
    expect(ad).toMatchObject({status: 'draft', description: 'Descrição integral cadastrada pelo assistente.'});
    const owners = await (await page.request.get('/api/backoffice/advertisers/')).json();
    expect(owners.find((a: any) => a.name === prefix + '-anunciante').businesses).toContain(business.id);
    const contracts = await (await page.request.get('/api/backoffice/subscriptions/')).json();
    expect(contracts.filter((s: any) => s.business === business.id)).toHaveLength(paid ? 1 : 0);
    await page.goto(`/backoffice/gestao/businesses/${business.slug}`);
    await expect(page.locator('#manage-description')).toHaveValue('Descrição integral cadastrada pelo assistente.');
    await page.locator('#manage-complement').fill('Cadastro revisado');
    const cover = page.locator('#manage-image_url').locator('..');
    await cover.locator('input[type=file]').setInputFiles(path.resolve('public/anuncios/top-carros.jpeg'));
    await expect(cover.locator('img')).toHaveAttribute('src', /^data:image/);
    let saved = await save(page, 'businesses');
    expect(saved.complement).toBe('Cadastro revisado');
    expect(saved.image_url).toContain(`/api/backoffice/businesses/${business.slug}/cover/`);
    const savedCover = await page.request.get(saved.image_url);
    expect(savedCover.status()).toBe(200);
    expect(savedCover.headers()['content-type']).toMatch(/^image\//);
    await page.goto(`/backoffice/gestao/businesses/${business.slug}`);
    await expect(page.locator('#manage-complement')).toHaveValue('Cadastro revisado');
    await expect(page.locator('#manage-image_url').locator('..').locator('img')).toHaveAttribute('src', saved.image_url);
    if (paid) {
      await page.locator('#manage-images').getByRole('button', {name: /Adicionar/}).click();
      await page.locator('#manage-images .mg-gallery-item').last().locator('input[type=file]').setInputFiles(path.resolve('public/anuncios/top-carros.jpeg'));
      await expect(page.locator('#manage-images img')).toHaveCount(2);
      saved = await save(page, 'businesses');
      expect(saved.gallery_images).toHaveLength(2);
      const secondPhoto = await page.request.get(saved.gallery_images[1].image);
      expect(secondPhoto.status()).toBe(200);
      const secondPhotoBytes = await secondPhoto.body();
      await page.goto(`/backoffice/gestao/businesses/${business.slug}`);
      await page.locator('#manage-images .mg-gallery-item').last().getByRole('button', {name: 'Mover acima'}).click();
      const reordered = await save(page, 'businesses');
      const firstReorderedPhoto = await page.request.get(reordered.gallery_images[0].image);
      expect(firstReorderedPhoto.status()).toBe(200);
      expect(await firstReorderedPhoto.body()).toEqual(secondPhotoBytes);
      await page.goto(`/backoffice/gestao/businesses/${business.slug}`);
    }
    await page.locator('#manage-images .mg-gallery-item').first().getByRole('button', {name: 'Remover', exact: true}).click();
    await page.locator('#manage-image_url').locator('..').getByRole('button', {name: 'Remover imagem'}).click();
    saved = await save(page, 'businesses');
    expect(saved.image_url).toBe('');
    expect(saved.gallery_images).toHaveLength(paid ? 1 : 0);
    await page.goto(`/backoffice/gestao/advertisements/${ad.id}`);
    await page.locator('#manage-description').fill('Conteúdo do anúncio revisado');
    await page.locator('#advertisement-status').selectOption('paused');
    const updatedAd = await save(page, 'advertisements');
    expect(updatedAd.status).toBe('paused');
    expect(updatedAd.description).toBe('Conteúdo do anúncio revisado');
    await page.goto(`/backoffice/gestao/advertisements/${ad.id}`);
    await expect(page.locator('#manage-description')).toHaveValue('Conteúdo do anúncio revisado');
    await page.reload();
    await expect(page.locator('#advertisement-status')).toHaveValue('paused', {timeout: 15000});
  });
}
