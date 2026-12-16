// Service worker do Monitor de Licitações: recebe as notificações (Web Push).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = { corpo: e.data && e.data.text() }; }
  const titulo = d.titulo || "Monitor de Licitações";
  e.waitUntil(self.registration.showNotification(titulo, {
    body: d.corpo || "Há novidades no monitor.",
    icon: "icone-192.png",
    badge: "favicon.png",
    tag: titulo.startsWith("URGENTE") ? "urgente" : "novos",
    renotify: true,
    requireInteraction: titulo.startsWith("URGENTE"),
    data: { url: d.url || self.registration.scope },
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || self.registration.scope;
  e.waitUntil((async () => {
    const abertas = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const c of abertas) {
      if (c.url.startsWith(self.registration.scope) && "focus" in c) {
        if (url !== c.url && "navigate" in c) await c.navigate(url).catch(() => {});
        await c.focus();
        return;
      }
    }
    await self.clients.openWindow(url);
  })());
});
