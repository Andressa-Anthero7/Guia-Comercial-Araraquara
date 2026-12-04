import { expect, test } from "@playwright/test";

const regulars = Array.from({length:25}, (_,i) => ({id:i+1, name:`Empresa ${String(i+1).padStart(2,'0')}`, slug:`empresa-${i+1}`, phone_whatsapp:'16999999999', street:'Rua Central', number:'10', city:'Araraquara', state:'SP', status:'active', is_featured:false, category:'servicos', neighborhood:'Centro', description:'Servicos locais', tags:[], image_url:'/fixture.svg'}));
const featured = Array.from({length:6}, (_,i) => ({...regulars[i], id:101+i, name:`Destaque ${i+1}`, slug:`destaque-${i+1}`, plan_type:'paid', is_featured:true}));
test.beforeEach(async ({page}) => {
 await page.route('**/api/**', route => {
  const url=new URL(route.request().url());
  if(url.pathname.endsWith('/api/privacy/cookie-consent/')) return route.fulfill({json:{consent:{version:3,analytics:false,marketing:false,external:false}}});
  if(url.pathname.endsWith('/api/businesses/directory/')) {
   const query=(url.searchParams.get('q')||'').toLowerCase();
   const page=Number(url.searchParams.get('page')||1), pageSize=Number(url.searchParams.get('page_size')||12), seed=Number(url.searchParams.get('order_seed')||0);
   const matches=(business:any) => !query || [business.name,business.description,business.neighborhood,business.category,...business.tags].some(value=>String(value||'').toLowerCase().includes(query));
   const rank=(id:number) => Math.imul(id ^ seed, 0x45d9f3b) >>> 0;
   const shuffle=(items:any[]) => items.filter(matches).sort((a,b)=>rank(a.id)-rank(b.id));
   const matchedFeatured=shuffle(featured), matchedRegular=shuffle(regulars);
   return route.fulfill({json:{featured:matchedFeatured,results:matchedRegular.slice((page-1)*pageSize,page*pageSize),count:matchedRegular.length,featured_count:matchedFeatured.length,page,page_size:pageSize,pages:Math.max(1,Math.ceil(matchedRegular.length/pageSize)),order_seed:123}});
  }
  return route.fulfill({json:[]});
 });
 await page.route('**/fixture.svg', route => route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300"><rect width="400" height="300" fill="gold"/></svg>'}));
});
const ids = (page: import('@playwright/test').Page) => page.locator('#comercios > div [id^="business-card-"]').evaluateAll(nodes=>nodes.filter(node=>!node.closest('[data-featured-carousel]')).map(node=>node.id));

test('pagination keeps every advertiser once and resets for search', async ({page}) => {
 await page.goto('/');
 await expect(page.getByRole('navigation',{name:'Páginas de anunciantes'})).toBeVisible();
 const first = await ids(page);
 expect(first).toHaveLength(12);
 await page.getByRole('button',{name:'Próxima página',exact:true}).click();
 await expect.poll(async()=>JSON.stringify(await ids(page)),{timeout:5000}).not.toBe(JSON.stringify(first));
 const second = await ids(page);
 expect(second).toHaveLength(12);
 await expect(page.locator('#regular-advertisers-title')).toBeFocused();
 await page.getByRole('button',{name:'Próxima página',exact:true}).click();
 await expect.poll(async()=> (await ids(page)).length,{timeout:5000}).toBe(1);
 const third = await ids(page);
 expect(third).toHaveLength(1);
 expect(new Set([...first,...second,...third]).size).toBe(25);
 await expect(page.getByRole('button',{name:'Próxima página',exact:true})).toBeDisabled();
 await page.getByRole('button',{name:'Página 1',exact:true}).click();
 await expect.poll(async()=>JSON.stringify(await ids(page)),{timeout:5000}).toBe(JSON.stringify(first));
 await page.getByRole('button',{name:'Próxima página',exact:true}).click();
 await page.getByRole('searchbox',{name:'Pesquisar anunciantes'}).fill('Empresa 25');
 await expect(page.locator('#business-card-25')).toBeVisible();
 await expect(page.getByRole('navigation',{name:'Páginas de anunciantes'})).toHaveCount(0);
 await page.getByRole('searchbox',{name:'Pesquisar anunciantes'}).fill('');
 await expect.poll(async()=>JSON.stringify(await ids(page)),{timeout:5000}).toBe(JSON.stringify(first));
 await expect(page.getByRole('button',{name:'Página anterior',exact:true})).toBeDisabled();
 await page.reload();
 await expect(page.getByRole('navigation',{name:'Páginas de anunciantes'})).toBeVisible();
 const reloaded = await ids(page);
 expect(reloaded).toHaveLength(12);
 expect(new Set(reloaded).size).toBe(12);
});

test('carousel rotates, pauses, and supports mobile navigation without overflow', async ({page}) => {
 await page.goto('/');
 const track = page.locator('[data-carousel-track]');
 await expect(track).toBeVisible();
 await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:10000}).toBeGreaterThan(0);
 await page.getByRole('button',{name:'Pausar destaques',exact:true}).click();
 await expect(page.getByRole('button',{name:'Retomar destaques',exact:true})).toHaveAttribute('aria-pressed','true');
 await page.getByRole('button',{name:'Próximo destaque',exact:true}).click();
 await expect.poll(()=>track.evaluate(node=>node.scrollLeft)).toBeGreaterThan(300);
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth)).toBe(true);
 await page.getByRole('button',{name:'Próxima página',exact:true}).click();
 await expect(page.getByRole('navigation',{name:'Páginas de anunciantes'})).toContainText('2 de 5');
});

test('reduced motion leaves automatic rotation off', async ({page}) => {
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto('/');
 const track=page.locator('[data-carousel-track]');
 await expect(track).toBeVisible();
 await page.clock.install();
 await page.clock.fastForward(12000);
 expect(await track.evaluate(node=>node.scrollLeft)).toBe(0);
});


test('mobile shows six advertisers, controls below carousel, search before pagination and events after', async ({page}) => {
 await page.setViewportSize({width:390,height:844});
 await page.goto('/');
 const paginator=page.getByRole('navigation',{name:'Páginas de anunciantes'});
 await expect(paginator).toBeVisible();
 expect(await ids(page)).toHaveLength(6);
 await expect.poll(async()=> (await ids(page)).length).toBe(6);
 const first=await ids(page);
 await page.getByRole('button',{name:'Próxima página',exact:true}).click();
 await expect.poll(async()=>JSON.stringify(await ids(page)),{timeout:5000}).not.toBe(JSON.stringify(first));
 expect(await ids(page)).toHaveLength(6);
 await expect(paginator).toContainText('2 de 5');
 await page.getByRole('searchbox',{name:'Pesquisar anunciantes'}).fill('Empresa 25');
 await expect(page.locator('#business-card-25')).toBeVisible();
 await expect(paginator).toHaveCount(0);
});


test.describe('mobile touch autoplay', () => {
 test.use({ viewport: {width:390,height:844}, hasTouch:true, isMobile:true });
 test('rotation starts automatically and resumes after touching arrows and swipe', async ({page}) => {
  test.setTimeout(60000);
  await page.goto('/');
  await expect(page.locator('#gca-page-loading')).toHaveCount(0, {timeout:20000});
  const track=page.locator('[data-carousel-track]');
  await track.scrollIntoViewIfNeeded();
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:10000}).toBeGreaterThan(0);
  await page.getByRole('button',{name:'Destaque anterior',exact:true}).tap();
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft)).toBeLessThan(5);
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:10000}).toBeGreaterThan(0);
  await track.dispatchEvent('touchstart');
  await track.evaluate(node=>node.scrollTo({left:0,behavior:'instant'}));
  await track.dispatchEvent('touchend');
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:10000}).toBeGreaterThan(0);
  await page.getByRole('button',{name:'Pausar destaques',exact:true}).tap();
  await expect(page.getByRole('button',{name:'Retomar destaques',exact:true})).toHaveAttribute('aria-pressed','true');
  // Explicit pause stays in effect, including after subsequent touch events.
  await page.waitForTimeout(500);
  const stopped=await track.evaluate(node=>node.scrollLeft);
  await page.clock.install();
  await page.clock.fastForward(12000);
  expect(await track.evaluate(node=>node.scrollLeft)).toBe(stopped);
  await page.clock.resume();
  await page.getByRole('button',{name:'Retomar destaques',exact:true}).tap();
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:10000}).not.toBe(stopped);
 });
});
