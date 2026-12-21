import { afterEach, describe, expect, it, vi } from 'vitest';
import type { AutomatonEntry } from '../api';
import { forgetAll } from '../clients/automatonCache';
import { closeDialog, dialog } from '../dialogs/dialogs.svelte';
import { blockingLock, dailiesLocked, lockedRunText, offersLocks, type AccountLocks, type LockState, type RunTarget } from './locks';
import { askPastLock, fetchLocks } from './locksApi';
import { runLockAnswer } from '../runs/commands/runLockCheck';

function entry(ops: string[]): AutomatonEntry {
  return {
    id: 'ZZZ-Automaton',
    status: { state: 'closed' },
    manifest: {
      app: 'ZZZ-Automaton',
      appVersion: '3.4.32',
      commonsVersion: '2.58.0',
      launchModes: [
        { key: 'open_game', label: 'Open the game', needsStage: false, endsInGame: true },
        { key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false },
        { key: 'hollow_zero', label: 'Do HZ Withered Domain', needsStage: false, endsInGame: false },
      ],
      macros: [{ id: 'do_dailies', label: 'Do dailies', section: 'Combination macros', needsGui: false, stagePicker: null }],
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

const HZ_MODE: RunTarget = { kind: 'mode', id: 'hollow_zero' };
const DAILIES_MODE: RunTarget = { kind: 'mode', id: 'dailies' };
const DAILIES_MACRO: RunTarget = { kind: 'macro', id: 'do_dailies' };

const HOLLOW_LOCKED: AccountLocks = {
  locks: [lock('Dailies', false), lock('HollowZero', true, 1_800_000_000)],
  modes: [
    { key: 'dailies', lock: 'Dailies', blocks: false },
    { key: 'hollow_zero', lock: 'HollowZero', blocks: true },
  ],
  macros: [{ id: 'do_dailies', lock: 'Dailies', blocks: false }],
};

const DAILIES_LOCKED: AccountLocks = {
  locks: [lock('Dailies', true, 1_800_000_000)],
  modes: [{ key: 'dailies', lock: 'Dailies', blocks: true }],
  macros: [{ id: 'do_dailies', lock: 'Dailies', blocks: true }],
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
  forgetAll();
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
    expect(dailiesLocked(DAILIES_LOCKED)).toBe(true);
  });

  it('names the lock that stops a launch mode or a macro, and none for one that would run', () => {
    expect(blockingLock(HOLLOW_LOCKED, HZ_MODE)?.unlocksAt).toBe(1_800_000_000);
    expect(blockingLock(HOLLOW_LOCKED, DAILIES_MODE)).toBeNull();
    expect(blockingLock(HOLLOW_LOCKED, DAILIES_MACRO)).toBeNull();
    expect(blockingLock(DAILIES_LOCKED, DAILIES_MACRO)?.id).toBe('Dailies');
    expect(blockingLock(HOLLOW_LOCKED, { kind: 'mode', id: 'open_game' })).toBeNull();
    expect(blockingLock(HOLLOW_LOCKED, { kind: 'macro', id: 'hollow_zero' })).toBeNull();
    expect(blockingLock(null, HZ_MODE)).toBeNull();
  });

  it('words the question after the reset kind of the lock, the name in quotes', () => {
    expect(lockedRunText('Do HZ Withered Domain', 'weekly', 1_800_000_000)).toBe('"Do HZ Withered Domain" is already done for the week. Run anyway?');
    expect(lockedRunText('Do dailies', 'daily', null)).toBe('"Do dailies" is already done for today. Run anyway?');
    const free = new Date(1_800_000_000 * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
    expect(lockedRunText('Expedition', 'cooldown', 1_800_000_000)).toBe(`"Expedition" is already done. Run anyway?\nFree again at ${free}`);
    expect(lockedRunText('Expedition', 'cooldown', null)).toBe('"Expedition" is already done. Run anyway?');
  });
});

describe('fetching the locks', () => {
  it('asks for the account through the settings command', async () => {
    const calls = serve([{ ok: true, ...HOLLOW_LOCKED }]);
    expect(await fetchLocks('pc', entry(['locks']), '0')).toEqual(HOLLOW_LOCKED);
    expect(calls).toEqual([{ action: 'settings', data: { automaton: 'ZZZ-Automaton', request: { op: 'locks', account: '0' } } }]);
  });

  it('reads no launch modes from an automaton that lists none', async () => {
    serve([{ ok: true, locks: HOLLOW_LOCKED.locks, macros: HOLLOW_LOCKED.macros }]);
    expect((await fetchLocks('pc', entry(['locks']), '0'))?.modes).toEqual([]);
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

describe('the warning before a locked run', () => {
  it('runs without a question when nothing stops it', async () => {
    expect(await askPastLock(HOLLOW_LOCKED, entry(['locks']), DAILIES_MODE)).toBe('run');
    expect(dialog.current).toBeNull();
  });

  it('offers Run anyway and Cancel for a launch mode', async () => {
    const answer = askPastLock(HOLLOW_LOCKED, entry(['locks']), HZ_MODE);
    expect(dialog.current?.desc).toBe('"Do HZ Withered Domain" is already done for the week. Run anyway?');
    expect([dialog.current?.okLabel, dialog.current?.cancelLabel]).toEqual(['Run anyway', 'Cancel']);
    closeDialog(true);
    expect(await answer).toBe('runAnyway');
  });

  it('names a macro by its label', async () => {
    const answer = askPastLock(DAILIES_LOCKED, entry(['locks']), DAILIES_MACRO);
    expect(dialog.current?.desc).toBe('"Do dailies" is already done for today. Run anyway?');
    closeDialog(false);
    expect(await answer).toBe('cancel');
  });

  it('checks the active account for a plain run', async () => {
    const calls = serve([{ ok: true, accounts: [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt' }], active: '1' }, { ok: true, ...HOLLOW_LOCKED }]);
    const answer = runLockAnswer('pc', entry(['locks']), HZ_MODE);
    await vi.waitFor(() => expect(dialog.current).not.toBeNull());
    closeDialog(true);
    expect(await answer).toBe('runAnyway');
    expect(calls[1]).toEqual({ action: 'settings', data: { automaton: 'ZZZ-Automaton', request: { op: 'locks', account: '1' } } });
  });

  it('checks the first account when an older automaton does not name the active one', async () => {
    const calls = serve([{ ok: true, accounts: [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt' }] }, { ok: true, ...HOLLOW_LOCKED }]);
    const answer = runLockAnswer('pc', entry(['locks']), HZ_MODE);
    await vi.waitFor(() => expect(dialog.current).not.toBeNull());
    closeDialog(false);
    expect(await answer).toBe('cancel');
    expect(calls[1]).toEqual({ action: 'settings', data: { automaton: 'ZZZ-Automaton', request: { op: 'locks', account: '0' } } });
  });

  it('just runs when the accounts cannot be read', async () => {
    serve([{ ok: false, error: 'failed', detail: 'pipe broke' }]);
    expect(await runLockAnswer('pc', entry(['locks']), HZ_MODE)).toBe('run');
  });
});
