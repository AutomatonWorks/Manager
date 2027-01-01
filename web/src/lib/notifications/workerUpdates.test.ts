import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});

async function start(supported = true) {
  const page = Object.assign(new EventTarget(), { visibilityState: 'visible' });
  const update = vi.fn().mockRejectedValueOnce(new Error('unreachable')).mockResolvedValue(undefined);
  const register = vi.fn(async () => ({ update }));
  vi.stubGlobal('document', page);
  vi.stubGlobal('window', { isSecureContext: supported, PushManager: class {} });
  vi.stubGlobal('navigator', { serviceWorker: { register } });
  const { startWorkerUpdates } = await import('./push');
  const stop = startWorkerUpdates();

  async function show(state: string): Promise<void> {
    page.visibilityState = state;
    page.dispatchEvent(new Event('visibilitychange'));
    await new Promise((resolve) => setTimeout(resolve));
  }
  return { update, register, show, stop };
}

it('looks for a newer worker each time the app is shown, also after a failure, until stopped', async () => {
  const { update, show, stop } = await start();
  await show('hidden');
  expect(update).not.toHaveBeenCalled();
  await show('visible');
  await show('visible');
  expect(update).toHaveBeenCalledTimes(2);
  stop();
  await show('visible');
  expect(update).toHaveBeenCalledTimes(2);
});

it('leaves a browser without push alone', async () => {
  const { register, show } = await start(false);
  await show('visible');
  expect(register).not.toHaveBeenCalled();
});
