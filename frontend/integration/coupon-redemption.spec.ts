import { test, expect } from "@playwright/test";

test("cupons mostram aviso de lançamento e preservam emissão e resgate na API", async ({ page, playwright }) => {
  test.setTimeout(120000);
  const admin = await playwright.request.newContext({ baseURL: "http://127.0.0.1:8001" });
  const cashier = await playwright.request.newContext({ baseURL: "http://127.0.0.1:8001" });
  const customer = await playwright.request.newContext({ baseURL: "http://127.0.0.1:8001" });
  try {
    await admin.get("/api/auth/csrf/");
    expect((await admin.post("/api/auth/login/", { data: { username: "portal-e2e-admin", password: "local-e2e-password" } })).ok()).toBeTruthy();
    const csrf = (await admin.storageState()).cookies.find(c => c.name === "csrftoken")!.value;
    const headers = { "X-CSRFToken": csrf };
    const businesses = await (await admin.get("/api/backoffice/businesses/")).json();
    const business = businesses.find((b: { name: string }) => b.name === "Contato legado de teste");
    expect((await admin.patch(`/api/backoffice/businesses/${business.slug}/`, { headers, data: { plan_type: "paid" } })).ok()).toBeTruthy();
    const created = await admin.post("/api/backoffice/coupons/", { headers, data: {
      business: business.slug, title: "Oferta de teste", description: "Oferta isolada de integração",
      discount_code: "TESTE20", quantity: 1, is_active: true,
    } });
    expect(created.status()).toBe(201);
    const coupon = await created.json();

    await page.goto("/area-do-anunciante/cupons");
    await page.getByLabel("Usuario", { exact: true }).fill("portal-e2e-advertiser");
    await page.getByLabel("Senha", { exact: true }).fill("local-e2e-password");
    await page.getByRole("button", { name: "Entrar", exact: true }).click();
    await expect(page.locator("#gca-coupons-coming-soon")).toBeVisible();
    await expect(page.getByRole("button", { name: "Editar cupom", exact: true })).toBeHidden();

    const claim = await customer.post(`/api/coupons/${coupon.id}/claim/`, { data: {
      customer_name: "Cliente Teste", whatsapp: "16999994321", consent: true,
    } });
    expect(claim.status()).toBe(201);
    expect(claim.headers()["cache-control"]).toContain("no-store");
    const voucher = await claim.json();
    expect(voucher.status).toBe("ready");
    expect((await customer.post(`/api/coupons/${coupon.id}/claim/`, { data: {
      customer_name: "Outro Cliente", whatsapp: "16999994322", consent: true,
    } })).status()).toBe(409);
    expect((await customer.get("/api/advertiser/vouchers/")).status()).toBe(403);

    await cashier.get("/api/auth/csrf/");
    expect((await cashier.post("/api/auth/advertiser/login/", { data: {
      username: "portal-e2e-advertiser", password: "local-e2e-password",
    } })).ok()).toBeTruthy();
    const cashierCsrf = (await cashier.storageState()).cookies.find(c => c.name === "csrftoken")!.value;
    const redeem = () => cashier.post("/api/advertiser/vouchers/", {
      headers: { "X-CSRFToken": cashierCsrf }, data: { code: voucher.code, confirm: true },
    });
    const redeemed = await redeem();
    expect(redeemed.status()).toBe(200);
    expect((await redeemed.json()).status).toBe("redeemed");
    expect((await redeem()).status()).toBe(409);
    expect((await admin.patch(`/api/backoffice/businesses/${business.slug}/`, {
      headers, data: { plan_type: business.plan_type },
    })).status()).toBe(200);
  } finally {
    await admin.dispose();
    await cashier.dispose();
    await customer.dispose();
  }
});
