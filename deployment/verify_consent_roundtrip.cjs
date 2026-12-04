const { chromium, expect } = require('../frontend/node_modules/@playwright/test');

(async () => {
  const browser = await chromium.launch();
  let context;
  try {
    context = await browser.newContext();
    const page = await context.newPage();
    const consentResponses = [];
    page.on('response', async response => {
      if (response.url().includes('/api/privacy/cookie-consent/') && response.request().method() === 'POST') consentResponses.push(await response.allHeaders());
    });
    const response = await page.goto('https://studioz.guiacomararaquara.com.br/', { waitUntil: 'networkidle' });
    expect(response.status()).toBe(200);
    const written = await page.evaluate(async () => {
      await fetch('/api/auth/csrf/', { credentials: 'include' });
      const csrf = document.cookie.split('; ').find(item => item.startsWith('csrftoken='))?.split('=').slice(1).join('=') ?? '';
      const save = await fetch('/api/privacy/cookie-consent/', {
        method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': decodeURIComponent(csrf) },
        body: JSON.stringify({ analytics: true, marketing: false, external: false }),
      });
      return { status: save.status, body: await save.json(), cookies: document.cookie };
    });
    await page.waitForLoadState('networkidle');
    expect(written.status).toBe(200);
    expect(written.body.consent.analytics).toBe(true);
    await page.reload({ waitUntil: 'networkidle' });
    const restored = await page.evaluate(async () => {
      const response = await fetch('/api/privacy/cookie-consent/', { credentials: 'include' });
      return { status: response.status, body: await response.json(), cookies: document.cookie };
    });
    const cookies = await context.cookies('https://studioz.guiacomararaquara.com.br');
    const session = cookies.find(cookie => cookie.name === 'sessionid');
    console.log(JSON.stringify({ post_status: written.status, post_saved: written.body, cookie_after_post: written.cookies, post_response_headers: consentResponses[0], after_reload: restored, session_key: session?.value ?? null }));
    expect(restored.status).toBe(200);
    expect(restored.body.consent.analytics).toBe(true);
  } finally {
    await context?.close();
    await browser.close();
  }
})().catch(error => { console.error(error.stack ?? error); process.exitCode = 1; });
