const { chromium } = require('../frontend/node_modules/@playwright/test');
const assert = require('node:assert/strict');
const origin = 'https://guiacomararaquara.com.br/';
async function waitSettled(page) {
  await page.waitForFunction(() => document.querySelector('[data-featured-carousel]')?.getAttribute('aria-busy') !== 'true');
  await page.waitForTimeout(650);
}
async function run(viewport) {
  const browser = await chromium.launch({ headless: true });
  try {
    const isMobile = viewport.width < 600;
    const context = await browser.newContext({ viewport, isMobile, hasTouch: isMobile });
    const page = await context.newPage();
    const api = [];
    page.on('response', response => { if (response.url().includes('/featured-rotation/')) api.push(response.status()); });
    await page.goto(origin, { waitUntil: 'domcontentloaded' });
    await page.locator('[data-carousel-track] > div').first().waitFor({ timeout: 30000 });
    await page.getByRole('button', { name: 'Pausar destaques' }).click();
    await page.waitForTimeout(700);
    const track = page.locator('[data-carousel-track]');
    const measure = async () => page.evaluate(() => {
      const el = document.querySelector('[data-carousel-track]');
      const box = el.getBoundingClientRect();
      const ids = [...el.children].map(w => ({
        id: w.querySelector('[id^="business-card-"]')?.id.replace('business-card-', ''),
        x: Math.round(w.getBoundingClientRect().left - box.left),
        right: Math.round(w.getBoundingClientRect().right - box.left),
      })).filter(item => item.id && item.right > 1 && item.x < box.width - 1);
      return { trackWidth: Math.round(el.clientWidth), scrollWidth: Math.round(el.scrollWidth), scrollLeft: Math.round(el.scrollLeft), ids };
    });
    const visibleCount = isMobile ? 1 : viewport.width >= 1024 ? 3 : 2;
    const before = await measure();
    assert.equal(before.ids.length, visibleCount, `Unexpected initial card count: ${JSON.stringify(before)}`);
    await page.getByRole('button', { name: /Próximo destaque/ }).click();
    await waitSettled(page);
    const after = await measure();
    assert.equal(after.ids.length, visibleCount);
    const seen = new Set([...before.ids, ...after.ids].map(item => item.id));
    if (isMobile) {
      assert.notEqual(after.ids[0].id, before.ids[0].id, 'Mobile next button did not advance');
      const session = await context.newCDPSession(page);
      const box = await track.boundingBox();
      const startX = Math.round(box.x + box.width * 0.95), endX = Math.round(box.x + box.width * 0.05), y = Math.round(box.y + box.height * 0.55);
      await session.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: startX, y }] });
      await session.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: endX, y }] });
      await session.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      await page.waitForTimeout(1100);
      let previous = await measure();
      assert.equal(previous.ids.length, 1, `Mobile swipe did not settle on one card: ${JSON.stringify(previous)}`);
      assert.notEqual(previous.ids[0].id, after.ids[0].id, 'Mobile swipe did not advance');
      for (let i = 0; i < 4; i++) {
        await page.getByRole('button', { name: /Próximo destaque/ }).click();
        await waitSettled(page);
        const current = await measure();
        assert.equal(current.ids.length, 1, `Mobile card count changed: ${JSON.stringify(current)}`);
        assert.notEqual(current.ids[0].id, previous.ids[0].id, `Mobile rotation stalled at step ${i + 1}`);
        assert(!seen.has(current.ids[0].id), `Mobile repeated advertiser ${current.ids[0].id}`);
        seen.add(current.ids[0].id);
        previous = current;
      }
      const noPageOverflow = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
      assert(noPageOverflow, 'Mobile page has horizontal overflow outside the carousel');
      assert(api.some(status => status === 200), 'Mobile carousel did not load the next batch');
      console.log(JSON.stringify({ viewport, before, after, swiped: await measure(), uniqueCards: seen.size, api }));
    } else {
      assert.equal(after.ids[0].id, before.ids[1].id, 'Desktop did not shift the next card to the left slot');
      assert.equal(after.ids[visibleCount - 2].id, before.ids[visibleCount - 1].id, 'Desktop did not shift the visible cards by exactly one position');
      assert.notEqual(after.ids[visibleCount - 1].id, before.ids[visibleCount - 1].id, 'Desktop did not reveal one new card on the right');
      let previous = after;
      for (let i = 0; i < 5; i++) {
        await page.getByRole('button', { name: /Próximo destaque/ }).click();
        await waitSettled(page);
        const current = await measure();
        assert.equal(current.ids.length, visibleCount, `Desktop card count changed: ${JSON.stringify(current)}`);
        assert.equal(current.ids[0].id, previous.ids[1].id, `Desktop shifted by other than one card on step ${i + 1}: ${JSON.stringify(previous)} -> ${JSON.stringify(current)}`);
        assert.equal(current.ids[visibleCount - 2].id, previous.ids[visibleCount - 1].id, `Desktop did not preserve the right cards on step ${i + 1}`);
        assert.notEqual(current.ids[visibleCount - 1].id, previous.ids[visibleCount - 1].id, `Desktop did not add a card on step ${i + 1}`);
        assert(!seen.has(current.ids[visibleCount - 1].id), `Desktop repeated advertiser ${current.ids[visibleCount - 1].id}`);
        seen.add(current.ids[visibleCount - 1].id);
        previous = current;
      }
      assert(api.some(status => status === 200), 'Desktop carousel did not load the next batch');
      console.log(JSON.stringify({ viewport, before, after, final: previous, uniqueCards: seen.size, api }));
    }
    await context.close();
  } finally { await browser.close(); }
}
(async()=>{ await run({width:1440,height:1000}); await run({width:1366,height:900}); await run({width:390,height:844}); })().catch(e=>{ console.error(e); process.exitCode=1; });
