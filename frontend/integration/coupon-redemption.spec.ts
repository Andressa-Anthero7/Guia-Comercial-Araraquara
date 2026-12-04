import { test, expect } from "@playwright/test";
import { PNG } from "pngjs";
import { BinaryBitmap, HybridBinarizer, RGBLuminanceSource, QRCodeReader } from "@zxing/library";

test("emissão, QR legível, login do caixa e resgate único com API real", async ({ page, playwright }, testInfo) => {
  test.setTimeout(120000);
  const admin = await playwright.request.newContext({ baseURL: "http://127.0.0.1:8001" });
  try {
    await admin.get("/api/auth/csrf/");
    expect((await admin.post("/api/auth/login/", { data: { username: "portal-e2e-admin", password: "local-e2e-password" } })).ok()).toBeTruthy();
    const token = (await admin.storageState()).cookies.find(c => c.name === "csrftoken")!.value;
    const headers = { "X-CSRFToken": token };
    const businesses = await (await admin.get("/api/backoffice/businesses/")).json();
    const business = businesses.find((b: { name: string }) => b.name === "Contato legado de teste");
    expect((await admin.patch(`/api/backoffice/businesses/${business.slug}/`, { headers, data: { plan_type: "paid", logo_image: "https://example.com/logo.png" } })).ok()).toBeTruthy();
    const created = await admin.post("/api/backoffice/coupons/", { headers, data: { business: business.slug, title: "Experiência exclusiva", description: "20% na primeira visita. Apresente o cupom no caixa.", discount_code: "VISITA20", is_active: true } });
    expect(created.status()).toBe(201);
    const coupon = await created.json();
    await page.route("https://example.com/logo.png", route => route.fulfill({ contentType: "image/svg+xml", body: '<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80"><rect width="80" height="80" fill="#183f33"/><text x="40" y="48" text-anchor="middle" fill="white" font-size="24">CE</text></svg>' }));
    // Configure quantity through the actual advertiser editor and inspect the shared preview.
    await page.goto("/area-do-anunciante/cupons");
    await page.getByLabel("Usuario", { exact: true }).fill("portal-e2e-advertiser");
    await page.getByLabel("Senha", { exact: true }).fill("local-e2e-password");
    await page.getByRole("button", { name: "Entrar", exact: true }).click();
    await page.getByRole("button", { name: "Editar cupom", exact: true }).click();
    await page.getByLabel("Quantidade total", { exact: true }).fill("1");
    const preview = page.getByRole("article", { name: "Prévia do cupom individual", exact: true });
    await expect(preview).toContainText(coupon.title);
    await expect(preview).toContainText("EXEMPLO · SEM VALOR");
    await expect(preview.getByAltText("Guia Comercial Araraquara")).toBeVisible();
    const previewSvg = await preview.locator("svg").evaluate(e => new XMLSerializer().serializeToString(e));
    expect(previewSvg).not.toContain("#cupom=");
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 900 });
      await preview.scrollIntoViewIfNeeded();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.screenshot({ path: testInfo.outputPath(`preview-${width}.png`), fullPage: true });
    }
    await page.getByRole("button", { name: "Salvar cupom", exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: "Cupom salvo." })).toBeVisible();
    await page.getByRole("button", { name: "Sair", exact: true }).click();
    await page.goto("/");
    await page.locator(`#coupon-card-${coupon.id}`).getByRole("button", { name: "Garantir meu cupom" }).click();
    const dialog = page.getByRole("dialog", { name: "Uma oferta com seu nome" });
    await dialog.getByLabel("Seu nome", { exact: true }).fill("Marina Teste");
    await dialog.getByLabel("WhatsApp com DDD").fill("(16) 99999-4321");
    await dialog.getByRole("checkbox").check();
    const issued = page.waitForResponse(r => r.url().includes(`/coupons/${coupon.id}/claim/`) && r.request().method() === "POST");
    await dialog.getByRole("button", { name: "Emitir meu cupom com QR Code" }).click();
    const response = await issued; expect(response.status()).toBe(201);
    const voucher = await response.json();
    // A depleted offer blocks new issuance but must not invalidate the issued voucher.
    expect((await page.request.post(`/api/coupons/${coupon.id}/claim/`, { data: { customer_name: "Outro Cliente", whatsapp: "16999995432", consent: true } })).status()).toBe(409);
    const available = await (await page.request.get("/api/coupons/")).json();
    expect(available.find((item: { id: number }) => item.id === coupon.id).remaining_quantity).toBe(0);
    const ticket = page.getByRole("article", { name: "Cupom individual" });
    await expect(ticket).toContainText("Marina Teste");
    await expect(ticket.getByAltText("Guia Comercial Araraquara")).toBeVisible();
    await expect(ticket.getByAltText(`Logomarca de ${business.name}`)).toBeVisible();
    const png = PNG.sync.read(await ticket.locator("svg").screenshot());
    const qrSvg = await ticket.locator("svg").evaluate(e => new XMLSerializer().serializeToString(e));
    const pixels = new Uint8ClampedArray(png.width * png.height);
    for (let i = 0; i < pixels.length; i++) pixels[i] = (png.data[i * 4] + 2 * png.data[i * 4 + 1] + png.data[i * 4 + 2]) / 4;
    const decoded = new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(new RGBLuminanceSource(pixels, png.width, png.height)))).getText();
    expect(decoded).toBe(`https://guiacomararaquara.com.br/area-do-anunciante/cupons#cupom=${voucher.code}`);
    expect(decoded).not.toContain("Marina");
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 900 });
      expect(await page.locator("dialog").evaluate(e => e.scrollWidth <= e.clientWidth)).toBe(true);
      await page.screenshot({ path: testInfo.outputPath(`voucher-${width}.png`) });
    }
    await page.emulateMedia({ media: "print" });
    await expect(ticket).toBeVisible();
    await expect(page.locator("#root")).toBeHidden();
    await page.emulateMedia({ media: "screen" });
    await page.getByRole("button", { name: "Fechar cupom", exact: true }).click();
    await page.reload();
    await expect(page.locator(`#coupon-card-${coupon.id}`).getByRole("button", { name: "Cupons esgotados" })).toBeDisabled();
    // Three simultaneous HTTP requests compete for one additional unit in the real SQLite DB.
    expect((await admin.patch(`/api/backoffice/coupons/${coupon.id}/`, { headers, data: { quantity: 2 } })).status()).toBe(200);
    const attempts = await Promise.all(["16999995432", "16999995433", "16999995434"].map(whatsapp => page.request.post(`/api/coupons/${coupon.id}/claim/`, { data: { customer_name: "Teste concorrente", whatsapp, consent: true } })));
    expect(attempts.map(r => r.status()).sort()).toEqual([201, 409, 409]);
    const stock = await (await admin.get(`/api/backoffice/coupons/${coupon.id}/`)).json();
    expect(stock).toMatchObject({ quantity: 2, issued_count: 2, remaining_quantity: 0 });
    // A phone-camera QR opens the protected cashier page and retains the code through login.
    await page.goto(`/area-do-anunciante/cupons#cupom=${voucher.code}`);
    await page.getByLabel("Usuario", { exact: true }).fill("portal-e2e-advertiser");
    await page.getByLabel("Senha", { exact: true }).fill("local-e2e-password");
    await page.getByRole("button", { name: "Entrar", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Resgate no caixa" })).toBeVisible();
    await expect(page.getByLabel("Localizar cupom")).toHaveValue(voucher.code);
    await expect(page.getByRole("article", { name: "Cupom individual" })).toContainText("Marina Teste");
    // Exercise the real decoder with a deterministic camera stream containing the issued QR.
    await page.evaluate(async svg => {
      const xml = new DOMParser().parseFromString(svg, "image/svg+xml");
      const size = Number(xml.documentElement.getAttribute("viewBox")!.split(" ")[2]) * 8;
      xml.documentElement.setAttribute("width", String(size));
      xml.documentElement.setAttribute("height", String(size));
      const picture = new Image();
      picture.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(xml));
      await picture.decode();
      const canvas = document.createElement("canvas"); canvas.width = size; canvas.height = size;
      const ctx = canvas.getContext("2d")!;
      const draw = () => { ctx.drawImage(picture, 0, 0); };
      draw();
      Object.defineProperty(navigator.mediaDevices, "getUserMedia", { configurable: true, value: async () => {
        const stream = canvas.captureStream(10); const timer = setInterval(draw, 100);
        const track = stream.getVideoTracks()[0]; const stop = track.stop.bind(track);
        track.stop = () => { clearInterval(timer); stop(); };
        return stream;
      } });
    }, qrSvg);
    await page.getByRole("button", { name: "Ler QR Code", exact: true }).click();
    await expect(page.getByRole("button", { name: "Fechar câmera" })).toHaveCount(0, { timeout: 20000 });
    await expect(page.getByLabel("Localizar cupom")).toHaveValue(voucher.code);
    await expect(page.getByRole("article", { name: "Cupom individual" })).toContainText("Marina Teste");
    await page.screenshot({ path: testInfo.outputPath("cashier-before.png"), fullPage: true });
    page.on("dialog", d => d.accept());
    await page.getByRole("button", { name: "Confirmar resgate no caixa", exact: true }).click();
    await expect(page.getByRole("status").filter({ hasText: "Resgate confirmado" })).toBeVisible();
    await expect(page.locator('.advertiser-coupon-card dt').filter({ hasText: /^Resgatados$/ }).locator('..').locator('dd')).toHaveText("1");
    await expect(page.getByRole("button", { name: "Confirmar resgate no caixa", exact: true })).toHaveCount(0);
    await page.reload();
    await expect(page.getByRole("article", { name: "Cupom individual" })).toContainText("Resgatado");
    await page.screenshot({ path: testInfo.outputPath("cashier-after.png"), fullPage: true });
    const csrf = (await page.context().cookies()).find(c => c.name === "csrftoken")!.value;
    expect((await page.request.post("/api/advertiser/vouchers/", { headers: { "X-CSRFToken": csrf }, data: { code: voucher.code, confirm: true } })).status()).toBe(409);
    await page.evaluate(() => Object.defineProperty(navigator.mediaDevices, "getUserMedia", { configurable: true, value: async () => { throw new Error("denied"); } }));
    await page.getByRole("button", { name: "Ler QR Code", exact: true }).click();
    await expect(page.getByRole("alert")).toContainText("Não foi possível abrir a câmera");
    await page.getByRole("button", { name: "Fechar câmera" }).click();
    await expect(page.getByLabel("Localizar cupom")).toBeEnabled();
  } finally { await admin.dispose(); }
});
