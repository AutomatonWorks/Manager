import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ClientInfo } from '../api';
import { closeDialog, dialog } from '../dialogs/dialogs.svelte';
import { askPower } from './power';
import { wakeAndWatch } from './wake';

const MINUTE_MS = 60_000;

const MAC = 'AA:BB:CC:00:11:22';

/** The order gets through; every later read of the clients is answered by `read`. */
function serveOrders(read: () => Response): void {
  vi.stubGlobal('fetch', vi.fn(async (_path: string, init?: RequestInit) =>
    (init?.method === 'POST' ? new Response(JSON.stringify({ ok: true, mac: MAC, result: { ok: true } })) : read())));
}

describe('watching a PC while the manager cannot be read', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    serveOrders(() => new Response('{}', { status: 502 }));
  });
  afterEach(() => {
    dialog.current = null;
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('stops waiting for a wake after three minutes, without calling the PC asleep', async () => {
    const watching = wakeAndWatch('pc', 'GAMING-PC');
    expect(dialog.current).toMatchObject({ title: 'Waking GAMING-PC', desc: 'Waiting for PC', timing: { label: 'Elapsed', time: '00m 00s' } });
    await vi.advanceTimersByTimeAsync(2 * MINUTE_MS);
    expect(dialog.current?.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(2 * MINUTE_MS);
    await watching;
    expect(dialog.current).toMatchObject({ title: "Couldn't check GAMING-PC", busy: false, targetMac: null });
  });

  it('stops waiting for a power action too', async () => {
    const watching = askPower({ clientId: 'pc', name: 'GAMING-PC', run: null } as ClientInfo, 'sleep');
    closeDialog(true);
    await vi.advanceTimersByTimeAsync(0);
    expect(dialog.current).toMatchObject({ busy: true, timing: { label: 'Elapsed', time: '00m 00s' } });
    await vi.advanceTimersByTimeAsync(4 * MINUTE_MS);
    await watching;
    expect(dialog.current).toMatchObject({ title: "Couldn't check GAMING-PC", busy: false, timing: null });
  });
});

describe('a wake that runs out of time', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    dialog.current = null;
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  async function wakeUntilTheEnd(hostReachable: boolean): Promise<void> {
    const clients = [{ clientId: 'pc', online: false, hostReachable, automatons: [] }];
    serveOrders(() => new Response(JSON.stringify({ clients })));
    const watching = wakeAndWatch('pc', 'GAMING-PC');
    await vi.advanceTimersByTimeAsync(4 * MINUTE_MS);
    await watching;
  }

  it('shows the address the manager sent to when the PC never answers', async () => {
    await wakeUntilTheEnd(false);
    expect(dialog.current).toMatchObject({ title: "GAMING-PC didn't respond", busy: false, targetMac: MAC });
  });

  it('leaves the address out when the PC is on without its client', async () => {
    await wakeUntilTheEnd(true);
    expect(dialog.current).toMatchObject({ title: 'GAMING-PC is on', busy: false, targetMac: null });
  });
});
