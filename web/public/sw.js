// Automaton Manager service worker: "Add to Home Screen", web push, and just
// enough caching that the app opens when the manager is out of reach.
//
// The rule is simple: the SHELL is cached, the DATA never is. A stale card
// pretending to be live is worse than no card, so every /api response is
// network-only - the page already dims itself and says so when a fetch fails
// (see lib/live.svelte.ts). Without this the same situation showed the
// browser's own error page instead of the app.

const CACHE = "am-shell-v1";
// built JS and CSS: Vite puts a content hash in the name, so a cached copy is never out of date
const ASSET_RE = /^\/assets\//;
const PAGE_RE = /^\/(?:index\.html)?$/;
// other same-origin GETs worth keeping (Ultra's list, at the Manager's paths: link favicons and icon SVGs under /api)
const SHELL_RE = /^\/(?:$|index\.html|icon-|favicon|manifest\.json|api\/links\/[^/]+\/icon$|api\/icons\/svg\/)/;

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

// Cache first: at a dead address the network takes longer to fail than the page waits for the app.
async function cacheFirst(request) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok) await cache.put(request, response.clone());
  return response;
}

// Keeps the page for offline use and drops the assets of older builds, which it no longer names.
async function keepPage(response) {
  const cache = await caches.open(CACHE);
  const html = await response.clone().text();
  await cache.put("/", response);
  for (const request of await cache.keys()) {
    const path = new URL(request.url).pathname;
    if (ASSET_RE.test(path) && !html.includes(path)) await cache.delete(request);
  }
}

// Network first, cache only as the fallback, for what can change under the same name.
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
        if (fresh.ok && PAGE_RE.test(url.pathname)) event.waitUntil(keepPage(fresh.clone()));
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

  if (ASSET_RE.test(url.pathname)) {
    event.respondWith(cacheFirst(request));
    return;
  }

  if (SHELL_RE.test(url.pathname)) {
    event.respondWith(networkFirst(request));
  }
});

async function closeNotifications(tags) {
  for (const tag of tags) {
    for (const notification of await self.registration.getNotifications({ tag })) notification.close();
  }
}

self.addEventListener("push", (event) => {
  let data = { title: "Automaton Manager", body: "", url: "/" };
  try { data = Object.assign(data, event.data.json()); } catch { /* no JSON payload: the defaults stand */ }
  if (data.close) {
    event.waitUntil(closeNotifications(data.close));
    return;
  }
  event.waitUntil(
    self.registration.showNotification(data.title, {
      body: data.body,
      tag: data.tag || "",
      renotify: Boolean(data.tag),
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
