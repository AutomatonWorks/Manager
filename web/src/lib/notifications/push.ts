/* The header bell's browser side, from Ultra's bell.js: the service worker that shows the pushes, and the
   subscription the browser keeps with its push service. The server routes are server/routes/Push.py. */

import { request } from '../api';


const WORKER_URL = '/sw.js';
const JSON_HEADERS = { 'Content-Type': 'application/json' };

/** Push needs a secure context (HTTPS, or localhost) and a browser with service workers and PushManager. */
export function pushSupported(): boolean {
  return window.isSecureContext && ('serviceWorker' in navigator) && ('PushManager' in window);
}

export function bellTitle(subscribed: boolean): string {
  return subscribed ? 'Push notifications ON. Click to disable' : 'Enable push notifications';
}

/** The VAPID key as the browser wants it: raw bytes from URL-safe base64. */
export function base64UrlToBytes(text: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (text.length % 4)) % 4);
  const raw = atob((text + padding).replace(/-/g, '+').replace(/_/g, '/'));
  const bytes = new Uint8Array(new ArrayBuffer(raw.length));
  for (let index = 0; index < raw.length; index++) {
    bytes[index] = raw.charCodeAt(index);
  }
  return bytes;
}

let registration: Promise<ServiceWorkerRegistration> | null = null;

function worker(): Promise<ServiceWorkerRegistration> {
  registration ??= navigator.serviceWorker.register(WORKER_URL).catch((error: unknown) => {
    // not kept, so the next press tries again
    registration = null;
    throw error;
  });
  return registration;
}

/** Looks for a newer worker every time the app comes back on screen: Android keeps an installed app open for days, and
    its old worker would not understand newer pushes. Returns the teardown. */
export function startWorkerUpdates(): () => void {
  if (!pushSupported()) {
    return () => {};
  }
  const onVisible = (): void => {
    if (document.visibilityState === 'visible') {
      worker()
        .then((current) => current.update())
        .catch(() => {
          // manager unreachable: the next return to the app tries again
        });
    }
  };
  document.addEventListener('visibilitychange', onVisible);
  return () => document.removeEventListener('visibilitychange', onVisible);
}

export async function currentSubscription(): Promise<PushSubscription | null> {
  return (await worker()).pushManager.getSubscription();
}

/** false when the user refused the browser's permission prompt. */
export async function enablePush(): Promise<boolean> {
  if ((await Notification.requestPermission()) !== 'granted') {
    return false;
  }
  const { key } = await request<{ key: string }>('/api/push/key');
  const subscription = await (await worker()).pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: base64UrlToBytes(key),
  });
  try {
    await request('/api/push/subscribe', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ subscription: subscription.toJSON() }),
    });
  } catch (error) {
    // the manager will not push to it, so it must not read as on
    await subscription.unsubscribe().catch(() => false);
    throw error;
  }
  return true;
}

export async function disablePush(subscription: PushSubscription): Promise<void> {
  await request('/api/push/unsubscribe', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify({ endpoint: subscription.endpoint }),
  });
  await subscription.unsubscribe();
}

/** Asks the manager to push a test notification to every subscribed browser; returns how many took it. */
export async function sendTestPush(): Promise<number> {
  return (await request<{ ok: boolean; sent: number }>('/api/push/test', { method: 'POST' })).sent;
}
