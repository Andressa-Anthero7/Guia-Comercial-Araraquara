self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

self.addEventListener("push", (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; }
  catch { data = {body: event.data.text()}; }
  event.waitUntil(
    self.registration.showNotification(data.title || "Guia Comercial Araraquara", {
      body: data.body || "Existe uma nova atualizacao no Backoffice.",
      icon: data.icon || "/assets/brand-logo.png",
      badge: "/assets/brand-logo.png",
      tag: data.tag || "backoffice-notification",
      data: { url: data.url || "/backoffice" }
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  let target = new URL('/backoffice', self.location.origin);
  try {
    const requested = new URL(event.notification.data?.url || '/backoffice', self.location.origin);
    if (requested.origin === self.location.origin) target = requested;
  } catch { /* Invalid links return to the backoffice. */ }
  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then(async (windows) => {
      const existing = windows.find((client) => new URL(client.url).origin === self.location.origin);
      if (existing) {
        await existing.navigate(target.href);
        return existing.focus();
      }
      return clients.openWindow(target.href);
    })
  );
});
