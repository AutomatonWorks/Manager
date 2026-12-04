// Automaton Manager service worker: "Add to Home Screen", web push, and just
// enough caching that the app opens when the manager is out of reach.
//
// The rule is simple: the SHELL is cached, the DATA never is. A stale card
// pretending to be live is worse than no card, so every /api response is
// network-only - the page already dims itself and says so when a fetch fails
// (see lib/live.svelte.ts). Without this the same situation showed the
// browser's own error page instead of the app.

const CACHE = "am-shell-v1";
// same-origin GETs that are safe to serve from cache first (Ultra's list, at the paths the Vite build and the
// Manager's routes use: built JS and CSS under /assets/, link favicons and icon SVGs under /api)
const SHELL_RE = /^\/(?:$|index\.html|assets\/|icon-|favicon|manifest\.json|api\/links\/[^/]+\/icon$|api\/icons\/svg\/)/;

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

// Network first, cache only as the fallback: the page itself is always fetched
// fresh, so a cached module beside it would run yesterday's JS against today's
// HTML after a deploy. Offline still works; the online case stops being a bet.
async function networkFirst(request) {
  const cache = await caches.open(CACHE);
  try {
    const response = await fetch(request);
    if (response && response.ok) cache.put(request, response.clone());
    return response;
  } catch {
    return (await cache.match(request)) || Response.error();
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // A navigation must show the app even with no manager: try the network, fall
  // back to the last good copy of the page itself.
  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(request);
        const cache = await caches.open(CACHE);
        if (fresh.ok) { cache.put("/", fresh.clone()); }
        return fresh;
      } catch {
        return (await caches.match("/")) || new Response(
          "<!doctype html><meta charset=utf-8><title>Automaton Manager</title>" +
          "<style>body{font:15px system-ui;margin:20vh auto;max-width:22rem;text-align:center;" +
          "color:#b4bacb;background:#0e0f13}</style>" +
          "<h1 style=font-size:17px>Can't reach the manager</h1>" +
          "<p>No route to the dashboard, and no copy of it saved yet.</p>",
          { headers: { "Content-Type": "text/html; charset=utf-8" } });
      }
    })());
    return;
  }

  if (SHELL_RE.test(url.pathname)) {
    event.respondWith(networkFirst(request));
  }
});

self.addEventListener("push", (event) => {
  let data = { title: "Automaton Manager", body: "", url: "/" };
  try { data = Object.assign(data, event.data.json()); } catch { /* no JSON payload: the defaults stand */ }
  event.waitUntil(
    self.registration.showNotification(data.title, {
      body: data.body,
      icon: "/icon-192.png",
      badge: "/icon-192.png",
      data: { url: data.url || "/" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || "/";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
      for (const c of list) {
        if ("focus" in c) return c.focus();
      }
      if (self.clients.openWindow) return self.clients.openWindow(url);
    })
  );
});
