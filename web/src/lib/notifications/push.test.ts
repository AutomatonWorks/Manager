import { afterEach, describe, expect, it, vi } from 'vitest';
import { base64UrlToBytes, bellTitle, enablePush } from './push';

describe('base64UrlToBytes', () => {
  it('decodes URL-safe base64 without padding', () => {
    expect(Array.from(base64UrlToBytes('-_8'))).toEqual([0xfb, 0xff]);
    expect(Array.from(base64UrlToBytes('AQID'))).toEqual([1, 2, 3]);
  });
});

describe('bellTitle', () => {
  it("tells on from off with Ultra's titles", () => {
    expect(bellTitle(true)).toBe('Push notifications ON. Click to disable');
    expect(bellTitle(false)).toBe('Enable push notifications');
  });
});

describe('enablePush', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('registers again after a failure, and drops a subscription the manager did not take', async () => {
    const unsubscribe = vi.fn(async () => true);
    const subscribe = vi.fn(async () => ({ toJSON: () => ({}), unsubscribe }));
    const register = vi.fn().mockRejectedValueOnce(new Error('no worker')).mockResolvedValue({ pushManager: { subscribe } });
    vi.stubGlobal('Notification', { requestPermission: async () => 'granted' });
    vi.stubGlobal('navigator', { serviceWorker: { register } });
    let accepts = false;
    vi.stubGlobal('fetch', vi.fn(async (path: string) =>
      new Response(JSON.stringify({ key: 'AQID' }), { status: (path.endsWith('/key') || accepts) ? 200 : 503 })));
    await expect(enablePush()).rejects.toThrow('no worker');
    await expect(enablePush()).rejects.toThrow('HTTP 503');
    expect(unsubscribe).toHaveBeenCalledTimes(1);
    accepts = true;
    expect(await enablePush()).toBe(true);
    expect([register.mock.calls.length, unsubscribe.mock.calls.length]).toEqual([2, 1]);
  });
});
