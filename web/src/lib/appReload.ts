/* The phone drawer's reload button. An installed app (PWA) has no browser reload and no pull-to-refresh, and Android
   keeps it alive for days, so after a deploy it can sit on an old build. The service worker is kept (unregistering it
   would drop the push subscription): only its caches go, then the page loads again from the manager. */

export async function reloadApp(): Promise<void> {
  try {
    const registrations = (await navigator.serviceWorker?.getRegistrations()) ?? [];
    await Promise.all(registrations.map((registration) => registration.update()));
    if ('caches' in window) {
      const keys = await caches.keys();
      await Promise.all(keys.map((key) => caches.delete(key)));
    }
  } catch {
    // an unreachable manager or a browser without the cache API: the reload below is still the point
  }
  location.reload();
}
