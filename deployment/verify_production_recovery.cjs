// Reads the received test link from a private file; never logs it or passwords.
const { chromium } = require('../frontend/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const output = path.resolve(__dirname, '../output/email-automation');
const account = JSON.parse(fs.readFileSync(path.join(output, 'account.private.json')));
const { url } = JSON.parse(fs.readFileSync(path.join(output, 'link.private.json')));
const target = new URL(url);
if (target.origin !== 'https://guiacomararaquara.com.br' || target.pathname !== '/anunciante/login' ||
    Buffer.from(target.searchParams.get('uid'), 'base64url').toString() !== String(account.user_id)) {
  throw Error('Link does not belong to this test account');
}
const password = crypto.randomBytes(24).toString('base64url');
const evidence = {};
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    page.setDefaultTimeout(20000);
    const confirmPath = '/api/auth/password-reset/confirm/';
    await page.goto(url);
    await page.locator('input[type=password]').nth(0).fill(password);
    await page.locator('input[type=password]').nth(1).fill(password);
    const confirmation = page.waitForResponse(r => r.url().endsWith(confirmPath) && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Salvar nova senha' }).click();
    evidence.resetStatus = (await confirmation).status();
    if (evidence.resetStatus !== 200) throw Error('Password reset failed');
    await page.getByRole('status').waitFor();
    await page.screenshot({ path: path.join(output, 'recovery-completed.png') });
    const saved = { ...account, newPassword: password };
    fs.writeFileSync(path.join(output, 'account.private.json'), JSON.stringify(saved));
    await page.goto(url);
    await page.locator('input[type=password]').nth(0).fill(password);
    await page.locator('input[type=password]').nth(1).fill(password);
    const reused = page.waitForResponse(r => r.url().endsWith(confirmPath) && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Salvar nova senha' }).click();
    evidence.reusedTokenStatus = (await reused).status();
    if (evidence.reusedTokenStatus !== 400) throw Error('Reused token was not rejected');
    await page.goto('https://guiacomararaquara.com.br/anunciante/login');
    await page.locator('input[autocomplete=username]').fill(account.username);
    await page.locator('input[autocomplete=current-password]').fill(account.password);
    const oldLogin = page.waitForResponse(r => r.url().endsWith('/api/auth/advertiser/login/') && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Entrar', exact: true }).click();
    evidence.oldPasswordStatus = (await oldLogin).status();
    if (evidence.oldPasswordStatus !== 400) throw Error('Old password still works');
    await page.locator('input[autocomplete=current-password]').fill(password);
    const newLogin = page.waitForResponse(r => r.url().endsWith('/api/auth/advertiser/login/') && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Entrar', exact: true }).click();
    const loginResult = await newLogin;
    evidence.newPasswordStatus = loginResult.status();
    if (loginResult.status() !== 200 || !(await loginResult.json()).is_advertiser) throw Error('New password login failed');
    await page.waitForURL('**/area-do-anunciante**');
    await page.reload({waitUntil:'networkidle'});
    evidence.sessionPersists = new URL(page.url()).pathname.startsWith('/area-do-anunciante');
    if (!evidence.sessionPersists) throw Error('Session did not persist');
    await page.screenshot({path:path.join(output,'test-account-login.png')});
    fs.writeFileSync(path.join(output,'recovery-verified.json'),JSON.stringify(evidence,null,2));
    console.log(JSON.stringify(evidence));
  } finally { await browser.close(); }
})().catch(() => { console.error('Recovery verification failed; inspect the test flow without logging secrets.'); process.exitCode = 1; });
