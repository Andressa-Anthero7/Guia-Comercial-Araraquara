import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/**", route => {
    const url = route.request().url();
    if (url.endsWith("/api/privacy/cookie-consent/")) return route.fulfill({ json: { consent: { version: 3, analytics: false, marketing: false, external: false } } });
    return route.fulfill({ json: url.endsWith("/api/events/")
      ? [{ id: 7, title: "Feira de teste", schedule_text: "Sábado às 10h", location: "Praça de teste", description: "Programação local", image_url: "" }] : [] });
  });
});

test("evento salva interesse pessoal no navegador sem contagem fictícia", async ({ page }) => {
  await page.goto("/eventos/");
  await expect(page.getByText("pessoas interessadas")).toHaveCount(0);
  await page.getByRole("button", { name: "Salvar evento", exact: true }).click();
  await expect(page.getByRole("button", { name: "Evento salvo", exact: true })).toHaveAttribute("aria-pressed", "true");
  await page.reload();
  await expect(page.getByText("Salvo neste navegador para consultar depois.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Evento salvo", exact: true }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "Salvar evento", exact: true })).toHaveAttribute("aria-pressed", "false");
});

test("evento informa falha ao salvar e permite tentar novamente", async ({ page }) => {
  await page.addInitScript(() => { Storage.prototype.setItem = () => { throw new Error("Blocked"); }; });
  await page.goto("/eventos/");
  await page.getByRole("button", { name: "Salvar evento", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("Não foi possível salvar");
  await expect(page.getByRole("button", { name: "Salvar evento", exact: true })).toHaveAttribute("aria-pressed", "false");
});


test("eventos tem página própria e navegação de retorno", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("#eventos")).toHaveCount(0);
  await page.locator("#nav-item-eventos").click();
  await expect(page).toHaveURL(/\/eventos\/$/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Eventos");
  await page.locator("#header-logo").click();
  await expect(page.locator("#comercios")).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/\/eventos\/$/);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.locator("#mobile-menu-toggle").click();
  const mobileEventButton = page.locator("#mobile-nav-item-eventos");
  await mobileEventButton.click();
  await expect(page).toHaveURL(/\/eventos\/$/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Eventos");
  await expect(page.locator("#comercios")).toHaveCount(0);
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", "https://guiacomararaquara.com.br/eventos/");
  await page.reload();
  await expect(page.getByText("Feira de teste")).toBeVisible();
  await page.locator("#header-logo").click();
  await expect(page.locator("#comercios")).toBeVisible();
  await page.goBack();
  await expect(page.getByText("Feira de teste")).toBeVisible();
});

test("atalho de eventos permanece bloqueado sem etiqueta e não navega", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/businesses/directory/**", route => route.fulfill({ json: { featured: [], results: [{ id: 8, name: "Empresa de teste", slug: "empresa-de-teste", status: "active", plan_type: "free", is_featured: false, category: "servicos", neighborhood: "Centro", city: "Araraquara", state: "SP", phone_whatsapp: "", description: "" }], count: 1, featured_count: 0, page: 1, page_size: 12, pages: 1, order_seed: 1 } }));
  await page.goto("/");
  const eventShortcut = page.locator("#directory-events-link");
  await expect(eventShortcut).toHaveAttribute("href", "/eventos/");
  await eventShortcut.click();
  await expect(page).toHaveURL(/\/eventos\/$/);
});


test("link antigo funciona na mesma pagina e em acesso direto", async ({ page }) => {
  await page.goto("/#comercios");
  await page.goto("/#eventos");
  await expect(page).toHaveURL(/\/eventos\/$/);
  await expect(page.getByText("Feira de teste")).toBeVisible();
  await page.goto("about:blank");
  await page.goto("/#eventos");
  await expect(page).toHaveURL(/\/eventos\/$/);
});


for (const brokenCover of [false, true]) {
  test(`gallery supplies cover when cover is ${brokenCover ? 'broken' : 'empty'}`, async ({ page }) => {
    await page.route('**/api/events/', route => route.fulfill({ json: [{ id: 7, title: 'Poster event', location: 'Centro', image_url: brokenCover ? '/broken-cover.png' : '', gallery_images: ['/poster.svg'] }] }));
    await page.route('**/broken-cover.png', route => route.fulfill({ status: 404 }));
    await page.route('**/poster.svg', route => route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="240"><rect width="120" height="240" fill="orange"/></svg>' }));
    await page.goto('/eventos/');
    const cover = page.getByRole('img', { name: 'Poster event' });
    await expect(cover).toHaveAttribute('src', '/poster.svg');
    await expect.poll(() => cover.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBe(120);
    await expect(cover).toHaveCSS('object-fit', 'contain');
    await expect(page.locator('#event-card-7 img[alt="Poster event"]')).toHaveCount(1);
  });
}

test('missing images show a placeholder without broken images', async ({ page }) => {
  await page.goto('/eventos/');
  await expect(page.locator('#event-card-7 [data-event-cover] img')).toHaveCount(0);
  await expect(page.locator('#event-card-7 [data-event-cover]')).toContainText('Imagem do evento');
});


test('events starts at the display after delayed loading and reload', async ({ page }) => {
  let releaseEvents!: () => void;
  const eventsReady = new Promise<void>(resolve => { releaseEvents = resolve; });
  await page.route('**/api/events/', async route => {
    await eventsReady;
    await route.fulfill({ json: Array.from({ length: 9 }, (_, index) => ({ id: index + 1, title: `Event ${index}`, location: 'Centro', description: 'Event description' })) });
  });
  await page.goto('/eventos/', { waitUntil: 'domcontentloaded' });
  await page.evaluate(() => window.scrollTo(0, 5000));
  releaseEvents();
  await expect(page.locator('#events-title')).toBeFocused();
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  await page.evaluate(() => window.scrollTo(0, 5000));
  await page.reload();
  await expect(page.locator('#events-title')).toBeFocused();
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  await page.evaluate(() => window.scrollTo(0, 5000));
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(0);
});
