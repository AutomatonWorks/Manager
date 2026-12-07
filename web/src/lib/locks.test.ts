import { afterEach, describe, expect, it, vi } from 'vitest';
import type { AutomatonEntry } from './api';
import { closeDialog, dialog } from './dialogs.svelte';
import { blockingLock, dailiesLocked, lockedRunText, offersLocks, type AccountLocks, type LockState } from './locks';
import { askPastLock, fetchLocks, macroLockAnswer } from './locksApi';

function entry(ops: string[]): AutomatonEntry {
  return {
    id: 'ZZZ-Automaton',
    status: { state: 'closed' },
    manifest: {
      app: 'ZZZ-Automaton',
      appVersion: '3.5.0',
      commonsVersion: '2.55.0',
      launchModes: [],
      macros: [{ id: 'do_hollow_zero', label: 'Hollow Zero', section: 'Weekly', needsGui: false, stagePicker: null }],
      remoteOps: ops,
      remoteSettings: {},
      locks: [
        { id: 'HollowZero', reset: 'weekly' },
        { id: 'Dailies', reset: 'daily' },
      ],
    },
  };
}

function lock(id: string, blocks: boolean, unlocksAt: number | null = null): LockState {
  return { id, held: blocks, ignored: false, blocks, unlocksAt, count: blocks ? 1 : 0, countMax: 1 };
}

const HOLLOW_LOCKED: AccountLocks = {
  locks: [lock('Dailies', false), lock('HollowZero', true, 1_800_000_000)],
  macros: [
    { id: 'do_hollow_zero', lock: 'HollowZero', blocks: true },
    { id: 'do_outposts', lock: 'Outposts', blocks: false },
  ],
};

/** The manager's command route answering with `result` (or failing with `status`), every call recorded. */
function serve(results: Record<string, unknown>[], status = 200) {
  const calls: Record<string, unknown>[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_path: string, init: RequestInit) => {
      calls.push(JSON.parse(String(init.body)) as Record<string, unknown>);
      const result = results[Math.min(calls.length, results.length) - 1];
      return new Response(JSON.stringify({ ok: true, result }), { status });
    }),
  );
  return calls;
}

afterEach(() => {
  vi.unstubAllGlobals();
  closeDialog(false);
});

describe('the lock info', () => {
  it('is only asked of an automaton that offers the locks op', () => {
    expect(offersLocks(entry(['status', 'locks']))).toBe(true);
    expect(offersLocks(entry(['status', 'read']))).toBe(false);
    expect(offersLocks(undefined)).toBe(false);
  });

  it('says the dailies are done only while the Dailies lock blocks', () => {
    expect(dailiesLocked(null)).toBe(false);
    expect(dailiesLocked(HOLLOW_LOCKED)).toBe(false);
    expect(dailiesLocked({ locks: [lock('Dailies', true)], macros: [] })).toBe(true);
  });

  it('names the lock that stops a macro, and none for a macro that would run', () => {
    expect(blockingLock(HOLLOW_LOCKED, 'do_hollow_zero')?.unlocksAt).toBe(1_800_000_000);
    expect(blockingLock(HOLLOW_LOCKED, 'do_outposts')).toBeNull();
    expect(blockingLock(HOLLOW_LOCKED, 'claim')).toBeNull();
    expect(blockingLock(null, 'do_hollow_zero')).toBeNull();
  });

  it('words the question after the reset kind of the lock', () => {
    expect(lockedRunText('Do Hollow Zero', 'weekly', 1_800_000_000)).toBe('Do Hollow Zero is already done for the week. Run anyway?');
    expect(lockedRunText('Claim', 'daily', null)).toBe('Claim is already done for today. Run anyway?');
    const free = new Date(1_800_000_000 * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
    expect(lockedRunText('Expedition', 'cooldown', 1_800_000_000)).toBe(`Expedition is already done. Run anyway?\nFree again at ${free}`);
    expect(lockedRunText('Expedition', 'cooldown', null)).toBe('Expedition is already done. Run anyway?');
  });
});

describe('fetching the locks', () => {
  it('asks for the account through the settings command', async () => {
    const calls = serve([{ ok: true, ...HOLLOW_LOCKED }]);
    expect(await fetchLocks('pc', entry(['locks']), '0')).toEqual(HOLLOW_LOCKED);
    expect(calls).toEqual([{ action: 'settings', data: { automaton: 'ZZZ-Automaton', request: { op: 'locks', account: '0' } } }]);
  });

  it('is no lock info when the automaton refuses or the request fails', async () => {
    serve([{ ok: false, error: 'unknown_account', detail: '7' }]);
    expect(await fetchLocks('pc', entry(['locks']), '7')).toBeNull();
    serve([{}], 504);
    expect(await fetchLocks('pc', entry(['locks']), '0')).toBeNull();
  });

  it('never asks an older automaton', async () => {
    const calls = serve([{ ok: true, ...HOLLOW_LOCKED }]);
    expect(await fetchLocks('pc', entry(['read']), '0')).toBeNull();
    expect(calls).toEqual([]);
  });
});

describe('the warning before a locked macro', () => {
  it('runs without a question when nothing stops the macro', async () => {
    expect(await askPastLock(HOLLOW_LOCKED, entry(['locks']), 'do_outposts')).toBe('run');
    expect(dialog.current).toBeNull();
  });

  it('offers Run anyway and Cancel', async () => {
    const answer = askPastLock(HOLLOW_LOCKED, entry(['locks']), 'do_hollow_zero');
    expect(dialog.current?.desc).toBe('Hollow Zero is already done for the week. Run anyway?');
    expect([dialog.current?.okLabel, dialog.current?.cancelLabel]).toEqual(['Run anyway', 'Cancel']);
    closeDialog(true);
    expect(await answer).toBe('runAnyway');
  });

  it('keeps the lock when cancelled', async () => {
    const answer = askPastLock(HOLLOW_LOCKED, entry(['locks']), 'do_hollow_zero');
    closeDialog(false);
    expect(await answer).toBe('cancel');
  });

  it('checks the active account for a plain run', async () => {
    const calls = serve([{ ok: true, accounts: [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt' }], active: '1' }, { ok: true, ...HOLLOW_LOCKED }]);
    const answer = macroLockAnswer('pc', entry(['locks']), 'do_hollow_zero');
    await vi.waitFor(() => expect(dialog.current).not.toBeNull());
    closeDialog(true);
    expect(await answer).toBe('runAnyway');
    expect(calls[1]).toEqual({ action: 'settings', data: { automaton: 'ZZZ-Automaton', request: { op: 'locks', account: '1' } } });
  });

  it('checks the first account when an older automaton does not name the active one', async () => {
    const calls = serve([{ ok: true, accounts: [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt' }] }, { ok: true, ...HOLLOW_LOCKED }]);
    const answer = macroLockAnswer('pc', entry(['locks']), 'do_hollow_zero');
    await vi.waitFor(() => expect(dialog.current).not.toBeNull());
    closeDialog(false);
    expect(await answer).toBe('cancel');
    expect(calls[1]).toEqual({ action: 'settings', data: { automaton: 'ZZZ-Automaton', request: { op: 'locks', account: '0' } } });
  });

  it('just runs when the accounts cannot be read', async () => {
    serve([{ ok: false, error: 'failed', detail: 'pipe broke' }]);
    expect(await macroLockAnswer('pc', entry(['locks']), 'do_hollow_zero')).toBe('run');
  });
});
