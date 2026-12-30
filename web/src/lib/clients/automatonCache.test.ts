import { afterEach, describe, expect, it, vi } from 'vitest';
import type { AutomatonEntry } from '../api';
import { CACHE_TTL_MS, cachedAccounts, cachedLocks, cachedValues, editorAccounts, forgetAll, forgetLocks, forgetValues, warmAutomaton } from './automatonCache';
import { knownAccounts } from './accountLists.svelte';

const ENTRY: AutomatonEntry = {
  id: 'ZZZ-Automaton',
  status: { state: 'closed' },
  manifest: {
    app: 'ZZZ-Automaton',
    appVersion: '3.4.32',
    commonsVersion: '2.58.0',
    launchModes: [],
    macros: [{ id: 'farm_mats', label: 'Farm Mats', section: 'Individual macros', needsGui: true, stagePicker: 'combat' }],
    remoteOps: ['accounts', 'read', 'locks'],
    remoteSettings: {},
    locks: [{ id: 'Dailies', reset: 'daily' }],
  },
};

const LOCKS = { ok: true, locks: [], modes: [], macros: [] };

/** The manager's routes: the settings command answers by op, the stage routes with an empty catalog. */
function serve(answers: Record<string, Record<string, unknown>>) {
  const asked: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init?: RequestInit) => {
      if ((init?.body === undefined) || path.endsWith('/prefill')) {
        asked.push(init?.body === undefined ? path : `${path} ${String(init.body)}`);
        return new Response(JSON.stringify(path.endsWith('/stages') ? { types: [] } : { available: false }));
      }
      const op = String((JSON.parse(String(init.body)) as { data: { request: { op: string } } }).data.request.op);
      asked.push(op);
      const result = answers[op];
      return result === undefined ? new Response('{}', { status: 502 }) : new Response(JSON.stringify({ ok: true, result }));
    }),
  );
  return asked;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  forgetAll();
});

describe('the automaton cache', () => {
  it('asks once within five minutes and again after', async () => {
    vi.useFakeTimers();
    const asked = serve({ accounts: { ok: true, accounts: [{ id: '0', name: 'Main' }], active: '0' } });
    await cachedAccounts('pc', 'ZZZ-Automaton');
    await cachedAccounts('pc', 'ZZZ-Automaton');
    expect(asked).toEqual(['accounts']);
    vi.advanceTimersByTime(CACHE_TTL_MS);
    await cachedAccounts('pc', 'ZZZ-Automaton');
    expect(asked).toEqual(['accounts', 'accounts']);
  });

  it('keeps each client, automaton and account apart', async () => {
    const asked = serve({ read: { ok: true, values: {}, pending: false } });
    await cachedValues('pc', 'ZZZ-Automaton', '0');
    await cachedValues('pc', 'ZZZ-Automaton', '1');
    await cachedValues('other', 'ZZZ-Automaton', '0');
    expect(asked).toEqual(['read', 'read', 'read']);
  });

  it('opens the editor in one request and keeps values out of the stored account list', async () => {
    const first = { values: { boost: 80 }, pending: true };
    const accounts = [{ id: '0', name: 'Main' }];
    const asked = serve({ accounts: { ok: true, accounts, active: '0', first } });
    const result = await editorAccounts('pc', ENTRY.id, true);
    expect(result.first).toEqual(first);
    expect(knownAccounts('pc', ENTRY.id)).toEqual({ accounts, active: '0' });
    expect(asked).toEqual(['accounts']);
    expect(vi.mocked(fetch).mock.calls[0][1]?.body).toContain('"includeFirst":true');
    await editorAccounts('pc', ENTRY.id, true);
    expect(asked).toEqual(['accounts', 'accounts']);
  });

  it('shares in-flight preloads, but older automatons receive plain requests', async () => {
    const asked = serve({ accounts: { ok: true, accounts: [] }, read: { ok: true, values: {} } });
    await Promise.all([cachedAccounts('pc', ENTRY.id), editorAccounts('pc', ENTRY.id, false)]);
    await Promise.all([cachedValues('pc', ENTRY.id, '0'), cachedValues('pc', ENTRY.id, '0', true)]);
    expect(asked).toEqual(['accounts', 'read']);
    expect(vi.mocked(fetch).mock.calls[0][1]?.body).not.toContain('includeFirst');
    await cachedValues('pc', ENTRY.id, '0', true);
    expect(asked).toEqual(['accounts', 'read', 'read']);
  });

  it('never keeps a failure', async () => {
    const asked = serve({});
    await expect(cachedAccounts('pc', 'ZZZ-Automaton')).rejects.toThrow();
    await expect(cachedAccounts('pc', 'ZZZ-Automaton')).rejects.toThrow();
    expect(asked).toEqual(['accounts', 'accounts']);
  });

  it('never keeps a missing lock list', async () => {
    const asked = serve({});
    expect(await cachedLocks('pc', ENTRY, '0')).toBeNull();
    expect(await cachedLocks('pc', ENTRY, '0')).toBeNull();
    expect(asked).toEqual(['locks', 'locks']);
  });

  it('reads an account again after a write to it, and the locks again after a run', async () => {
    const asked = serve({ read: { ok: true, values: {}, pending: false }, locks: LOCKS });
    await cachedValues('pc', 'ZZZ-Automaton', '0');
    await cachedLocks('pc', ENTRY, '0');
    forgetValues('pc', 'ZZZ-Automaton', '0');
    forgetLocks('pc', 'ZZZ-Automaton');
    await cachedValues('pc', 'ZZZ-Automaton', '0');
    await cachedLocks('pc', ENTRY, '0');
    expect(asked).toEqual(['read', 'locks', 'read', 'locks']);
  });

  it('warms the accounts, the active account and the stage picker before the Run click', async () => {
    const asked = serve({
      accounts: { ok: true, accounts: [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt', uid: '800000002' }], active: '1' },
      read: { ok: true, values: {}, pending: false },
      locks: LOCKS,
    });
    warmAutomaton('pc', ENTRY);
    await vi.waitFor(() => expect(asked).toHaveLength(5));
    expect(asked).toEqual(expect.arrayContaining(['accounts', 'read', 'locks', '/api/clients/pc/zzz/stages?automaton=ZZZ-Automaton', '/api/zzz/prefill {"uid":"800000002"}']));
    await cachedAccounts('pc', 'ZZZ-Automaton');
    await cachedValues('pc', 'ZZZ-Automaton', '1');
    await cachedLocks('pc', ENTRY, '1');
    expect(asked).toHaveLength(5);
  });
});
