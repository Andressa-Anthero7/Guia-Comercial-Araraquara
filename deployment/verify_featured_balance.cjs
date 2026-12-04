const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

const output = path.resolve(__dirname, '../output/featured-balance-2026-12-03/production-verification.json');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const directoryResponses = [];
  const pageErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('response', async response => {
    if (!response.url().includes('/api/businesses/directory/')) return;
    try {
      directoryResponses.push({
        seed: new URL(response.url()).searchParams.get('order_seed'),
        status: response.status(),
        data: await response.json(),
      });
    } catch {}
  });

  try {
    await page.goto('https://guiacomararaquara.com.br/', { waitUntil: 'domcontentloaded' });
    await page.locator('#gca-page-loading').waitFor({ state: 'detached', timeout: 45000 });
    await page.locator('[data-featured-carousel]').waitFor({ timeout: 45000 });
    await expect(page.locator('script[src*="featured-balanced-rotation-v1.js"]')).toHaveCount(1);
    await expect.poll(() => directoryResponses.length, { timeout: 45000 }).toBeGreaterThan(0);
    const first = directoryResponses[0];
    expect(first.status).toBe(200);
    expect(first.data.featured.length).toBeLessThanOrEqual(3);
    expect(first.data.featured_count).toBe(first.data.featured.length);

    const firstIds = first.data.featured.map(item => item.id);
    await page.getByRole('button', { name: 'Próxima página', exact: true }).click();
    await expect.poll(() => directoryResponses.length, { timeout: 15000 }).toBeGreaterThan(1);
    const pageTwo = directoryResponses[1];
    expect(pageTwo.status).toBe(200);
    expect(pageTwo.data.featured.map(item => item.id)).toEqual(firstIds);
    expect(pageTwo.seed).toBe(first.seed);

    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.locator('[data-featured-carousel]').waitFor({ timeout: 45000 });
    await expect.poll(() => directoryResponses.length, { timeout: 45000 }).toBeGreaterThan(2);
    const nextVisit = directoryResponses[2];
    expect(nextVisit.status).toBe(200);
    expect(nextVisit.seed).not.toBe(first.seed);
    expect(nextVisit.data.featured.length).toBeLessThanOrEqual(3);
    if (firstIds.length === 3 && nextVisit.data.featured.length === 3) {
      expect(nextVisit.data.featured.map(item => item.id).some(id => firstIds.includes(id))).toBe(false);
    }
    expect(pageErrors).toEqual([]);

    const result = {
      site_status: 200,
      rotation_script_loaded: true,
      maximum_featured_per_batch: Math.max(first.data.featured.length, nextVisit.data.featured.length),
      batch_stable_across_pages: true,
      visit_seed_changes_after_reload: true,
      successive_batches_disjoint: firstIds.length === 3 && nextVisit.data.featured.length === 3,
      javascript_errors: pageErrors,
    };
    fs.mkdirSync(path.dirname(output), { recursive: true });
    fs.writeFileSync(output, JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
