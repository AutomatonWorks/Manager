import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ClientInfo } from '../api';
import { closeDialog, dialog } from '../dialogs/dialogs.svelte';
import { askPower } from './power';
import { wakeAndWatch } from './wake';

const MINUTE_MS = 60_000;

/** The order gets through, every later read of the clients fails. */
function serveOnlyOrders(): void {
  vi.stubGlobal('fetch', vi.fn(async (_path: string, init?: RequestInit) =>
    (init?.method === 'POST' ? new Response(JSON.stringify({ ok: true, mac: '', result: { ok: true } })) : new Response('{}', { status: 502 }))));
}

describe('watching a PC while the manager cannot be read', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    serveOnlyOrders();
  });
  afterEach(() => {
    dialog.current = null;
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('stops waiting for a wake after three minutes, without calling the PC asleep', async () => {
    const watching = wakeAndWatch('pc', 'GAMING-PC');
    await vi.advanceTimersByTimeAsync(2 * MINUTE_MS);
    expect(dialog.current?.busy).toBe(true);
    await vi.advanceTimersByTimeAsync(2 * MINUTE_MS);
    await watching;
    expect(dialog.current).toMatchObject({ title: "Couldn't check GAMING-PC", busy: false });
  });

  it('stops waiting for a power action too', async () => {
    const watching = askPower({ clientId: 'pc', name: 'GAMING-PC', run: null } as ClientInfo, 'sleep');
    closeDialog(true);
    await vi.advanceTimersByTimeAsync(4 * MINUTE_MS);
    await watching;
    expect(dialog.current).toMatchObject({ title: "Couldn't check GAMING-PC", busy: false });
  });
});
