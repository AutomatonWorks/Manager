/* The header bell's browser side, from Ultra's bell.js: the service worker that shows the pushes, and the
   subscription the browser keeps with its push service. The server routes are server/routes/Push.py. */

import { request } from './api';

/** Push needs a secure context (HTTPS, or localhost) and a browser with service workers and PushManager. */
export type PushSupport = 'ok' | 'insecure' | 'unsupported';

const WORKER_URL = '/sw.js';
const JSON_HEADERS = { 'Content-Type': 'application/json' };

export function pushSupport(): PushSupport {
  if (!window.isSecureContext) {
    return 'insecure';
  }
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
    return 'unsupported';
  }
  return 'ok';
}

export function bellTitle(support: PushSupport, subscribed: boolean): string {
  if (support === 'insecure') {
    return 'Push notifications need HTTPS (or localhost): open the dashboard over HTTPS to enable them';
  }
  if (support === 'unsupported') {
    return 'This browser does not support push notifications';
  }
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
  registration ??= navigator.serviceWorker.register(WORKER_URL);
  return registration;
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
  await request('/api/push/subscribe', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify({ subscription: subscription.toJSON() }),
  });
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
