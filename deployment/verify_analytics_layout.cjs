const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch();
  const checks = [];
  try {
    for (const width of [1366, 1920]) {
      const context = await browser.newContext({ viewport: { width, height: 1000 } });
      await context.addCookies([{ name: 'sessionid', value: process.env.GCA_VERIFY_SESSION, domain: 'guiacomararaquara.com.br', path: '/', secure: true, httpOnly: true, sameSite: 'Lax' }]);
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      const response = await page.goto('https://guiacomararaquara.com.br/backoffice', { waitUntil: 'networkidle' });
      expect(response.status()).toBe(200);
      if (width === 1366) {
        const apiHealth = await page.evaluate(async () => {
          const healthResponse = await fetch('/api/health/');
          const health = await healthResponse.json();
          const missingResponse = await fetch('/api/__gca_release_audit_missing__/');
          const missingBody = await missingResponse.text();
          return { health_status: healthResponse.status, health, missing_status: missingResponse.status, debug_page_exposed: /Using the URLconf|DEBUG = True|Traceback/i.test(missingBody) };
        });
        expect(apiHealth.health_status).toBe(200);
        expect(apiHealth.health.status).toBe('ok');
        expect(apiHealth.missing_status).toBe(404);
        expect(apiHealth.debug_page_exposed).toBe(false);
      }
      const opened = await page.evaluate(() => {
        const button = [...document.querySelectorAll('.mg-sidebar nav button')].find(item => item.textContent.includes('Analytics'));
        if (!button) return false;
        button.click();
        return true;
      });
      expect(opened).toBe(true);
      await expect(page.getByRole('tab', { name: 'Visão geral' })).toBeVisible();
      await expect(page.locator('.analytics-chart-svg')).toBeVisible();
      const layout = await page.evaluate(() => {
        const rect = selector => {
          const element = document.querySelector(selector);
          const box = element?.getBoundingClientRect();
          return box ? { x: Math.round(box.x), y: Math.round(box.y), width: Math.round(box.width), height: Math.round(box.height) } : null;
        };
        return {
          management: rect('#management-content'),
          periodBar: rect('.analytics-period-bar'),
          tabs: rect('.analytics-view-tabs'),
          chart: rect('.analytics-chart-svg'),
          dashboardWidth: getComputedStyle(document.querySelector('#management-content')).maxWidth,
          horizontalOverflow: document.documentElement.scrollWidth > innerWidth + 1,
        };
      });
      expect(layout.horizontalOverflow).toBe(false);
      expect(layout.chart.width).toBeGreaterThan(800);
      expect(Math.abs(layout.periodBar.y - layout.tabs.y)).toBeLessThan(12);
      expect(errors).toEqual([]);
      const normalizeLabel = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
      const engagementLabels = (await page.locator('.analytics-channel strong').allTextContents()).map(normalizeLabel);
      expect(engagementLabels).toContain('conheca nossa empresa');
      expect(engagementLabels).toContain('avaliacoes');
      const businessSearch = page.locator('#analytics-business-search');
      await businessSearch.click();
      const businessList = page.locator('#analytics-business-options');
      await expect(businessList).toBeVisible();
      const allOptions = await businessList.locator('[role="option"]').count();
      expect(allOptions).toBeGreaterThan(12);
      const firstBusiness = businessList.locator('[role="option"]').nth(1);
      const selectedBusinessName = await firstBusiness.innerText();
      await firstBusiness.click();
      await expect(page.locator('.analytics-context')).toContainText(selectedBusinessName);
      const selectedEngagementLabels = (await page.locator('.analytics-channel strong').allTextContents()).map(normalizeLabel);
      expect(selectedEngagementLabels).toContain('conheca nossa empresa');
      expect(selectedEngagementLabels).toContain('avaliacoes');
      await businessSearch.click();
      await businessSearch.fill('AGROBAR');
      await expect(page.getByRole('option', { name: /AGROBAR/i })).toBeVisible();
      const matchingOptions = await businessList.locator('[role="option"]').count();
      if (width === 1366) {
        const advertiserSlug = new URL(page.url()).searchParams.get('anunciante');
        expect(advertiserSlug).toBeTruthy();
        await page.getByRole('tab', { name: 'Listagem de desempenho' }).click();
        await expect.poll(() => new URL(page.url()).pathname).toContain('/analytics/listagem-desempenho');
        await page.getByRole('button', { name: '7 dias' }).click();
        await expect.poll(() => new URL(page.url()).searchParams.get('periodo')).toBe('7d');
        await expect(page.locator('.analytics-context')).toContainText(selectedBusinessName);
        await page.getByRole('button', { name: 'Ampliar e filtrar lista' }).click();
        await page.getByLabel('Filtrar por canal').selectOption('reviews');
        await expect.poll(() => new URL(page.url()).searchParams.get('canal')).toBe('reviews');
        await page.reload({ waitUntil: 'networkidle' });
        await expect(page.getByRole('tab', { name: 'Listagem de desempenho' })).toHaveAttribute('aria-selected', 'true');
        await expect(page.locator('.analytics-context')).toContainText(selectedBusinessName);
        expect(new URL(page.url()).searchParams.get('anunciante')).toBe(advertiserSlug);
        expect(new URL(page.url()).searchParams.get('canal')).toBe('reviews');
        await page.goBack();
        await expect.poll(() => new URL(page.url()).searchParams.get('canal')).toBeNull();
        await page.goForward();
        await expect.poll(() => new URL(page.url()).searchParams.get('canal')).toBe('reviews');
      }
      await page.locator('.analytics-hero h1').click();
      checks.push({ viewport: width, ...layout, business_options: allOptions, agrobar_search_results: matchingOptions, javascript_errors: errors });
      if (width === 1920) await page.screenshot({ path: 'output/analytics-click-tracking-2026-12-03/analytics-desktop-1920.png', fullPage: true });
      await context.close();
    }
  } finally {
    await browser.close();
    const output = 'output/analytics-click-tracking-2026-12-03/analytics-layout-browser.json';
    fs.mkdirSync(path.dirname(output), { recursive: true });
    fs.writeFileSync(output, JSON.stringify({ checked_at: new Date().toISOString(), checks }, null, 2));
  }
  console.log(JSON.stringify(checks, null, 2));
})().catch(error => { console.error(error.stack ?? error); process.exitCode = 1; });
