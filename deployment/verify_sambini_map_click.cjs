const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const { spawnSync } = require('node:child_process');

(async () => {
  const browser = await chromium.launch();
  let context;
  let sessionKey = '';
  try {
    context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();
    const response = await page.goto('https://sambini.guiacomararaquara.com.br/', { waitUntil: 'networkidle' });
    expect(response.status()).toBe(200);
    const consentResponse = await page.evaluate(async () => {
      await fetch('/api/auth/csrf/', { credentials: 'include' });
      const csrf = document.cookie.split('; ').find(item => item.startsWith('csrftoken='))?.split('=').slice(1).join('=') ?? '';
      const response = await fetch('/api/privacy/cookie-consent/', {
        method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': decodeURIComponent(csrf) },
        body: JSON.stringify({ analytics: true, marketing: false, external: false }),
      });
      return { status: response.status, body: await response.json() };
    });
    expect(consentResponse.status).toBe(200);
    const cookies = await context.cookies('https://sambini.guiacomararaquara.com.br');
    sessionKey = cookies.find(cookie => cookie.name === 'sessionid')?.value ?? '';

    const events = [];
    await page.route('**/api/businesses/**/events/', async route => {
      events.push({ url: route.request().url(), ...route.request().postDataJSON() });
      await route.fulfill({ status: 204 });
    });
    await page.reload({ waitUntil: 'networkidle' });
    const consent = await page.evaluate(async () => (await (await fetch('/api/privacy/cookie-consent/', { credentials: 'include' })).json()).consent);
    expect(consent?.analytics).toBe(true);
    const explore = page.getByRole('link', { name: /Conheça nossa empresa/i });
    await expect(explore).toBeVisible();
    const exploreAppearance = await explore.evaluate(element => ({
      arrow: !!element.querySelector('svg'),
      border: getComputedStyle(element).borderTopWidth,
      background: getComputedStyle(element).backgroundColor,
    }));
    expect(exploreAppearance.arrow).toBe(true);
    await page.screenshot({ path: 'output/analytics-click-tracking-2026-12-03/sambini-hero-1440.png', fullPage: false });
    const whatsappLink = page.getByRole('link', { name: /^Falar no WhatsApp$/i });
    await expect(whatsappLink).toBeVisible();
    const whatsappPopupPromise = context.waitForEvent('page');
    await whatsappLink.click();
    const whatsappPopup = await whatsappPopupPromise;
    await whatsappPopup.close();
    const mapLink = page.getByRole('link', { name: /^Como chegar$/i });
    await expect(mapLink).toBeVisible();
    await mapLink.click();
    const aboutLink = page.getByRole('link', { name: /Conheça nossa empresa/i });
    await aboutLink.click();
    const reviewsLink = page.locator('.premium-section-nav a[href="#landing-reviews"]');
    await reviewsLink.scrollIntoViewIfNeeded();
    await reviewsLink.click();
    await expect.poll(() => ['whatsapp','map','about','reviews'].every(type => events.some(event => event.event === type))).toBe(true);
    console.log(JSON.stringify({
      business: 'Sambini Sorvetes',
      analytics_consent_restored_after_reload: consent.analytics,
      map_action_sent: events.some(event => event.event === 'map'),
      whatsapp_action_sent: events.some(event => event.event === 'whatsapp'),
      about_action_sent: events.some(event => event.event === 'about'),
      reviews_action_sent: events.some(event => event.event === 'reviews'),
      captured_events: events,
      database_writes: 0,
      temporary_session_key: sessionKey,
    }));
    expect(events.some(event => event.event === 'map')).toBe(true);
  } finally {
    await context?.close();
    await browser.close();
    if (sessionKey) {
      const cleanup = spawnSync('python', ['deployment/verify_analytics_event_path.py', sessionKey], { encoding: 'utf8' });
      if (cleanup.status !== 0) throw new Error(cleanup.stderr || cleanup.stdout || 'Failed to remove the temporary verification session.');
    }
  }
})().catch(error => { console.error(error.stack ?? error); process.exitCode = 1; });
