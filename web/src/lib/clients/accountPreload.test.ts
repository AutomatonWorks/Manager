import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { AutomatonEntry, ClientInfo, RunState } from '../api';
import { hasSeveralAccounts, knownAccounts } from './accountLists.svelte';
import { forgetPreloaded, preloadAccounts } from './accountPreload';
import { forgetAll } from './automatonCache';

const IDLE: AutomatonEntry['status'] = { state: 'idle', macro: '', step: '', run: null, lastEnd: null };
const RUNNING: RunState = { state: 'running', automaton: 'ZZZ-Automaton', step: 1, total: 1 };

function entry(id: string, status: AutomatonEntry['status'] = { state: 'closed' }, remoteOps = ['accounts']): AutomatonEntry {
  return {
    id, status,
    manifest: { app: id, appVersion: '1.0.0', commonsVersion: '1.0.0', launchModes: [], macros: [], remoteOps, remoteSettings: {}, locks: [] },
  };
}

function client(automatons: AutomatonEntry[], changes: Partial<ClientInfo> = {}): ClientInfo {
  return {
    clientId: 'pc', name: 'PC', version: '1.0.0', online: true, connectedAt: 1, lastSeen: 0, automatons, mac: '', ip: '',
    hostReachable: null, run: null, runAge: null, ...changes,
  };
}

let asked: string[] = [];
let accounts: object[] = [];

beforeEach(() => {
  asked = [];
  accounts = [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt' }];
  vi.stubGlobal('fetch', vi.fn(async (_path: string, init: RequestInit) => {
    asked.push((JSON.parse(String(init.body)) as { data: { automaton: string } }).data.automaton);
    return new Response(JSON.stringify({ ok: true, result: { ok: true, accounts, active: '0' } }));
  }));
});

afterEach(() => {
  vi.unstubAllGlobals();
  forgetAll();
  forgetPreloaded();
});

describe('preloadAccounts', () => {
  it('reads every automaton once, however many polls follow', async () => {
    const pc = client([entry('ZZZ-Automaton'), entry('Genshin-Automaton')]);
    preloadAccounts([pc]);
    preloadAccounts([pc]);
    await vi.waitFor(() => expect(knownAccounts('pc', 'Genshin-Automaton')?.active).toBe('0'));
    preloadAccounts([pc]);
    expect(asked).toEqual(['ZZZ-Automaton', 'Genshin-Automaton']);
    expect(hasSeveralAccounts('pc', 'ZZZ-Automaton')).toBe(true);
  });

  it('skips an offline PC and an automaton without accounts', () => {
    preloadAccounts([client([entry('ZZZ-Automaton')], { online: false }), client([entry('Old-Automaton', IDLE, [])])]);
    expect(asked).toEqual([]);
  });

  it('reads again when the PC reconnects', () => {
    preloadAccounts([client([entry('ZZZ-Automaton')])]);
    preloadAccounts([client([entry('ZZZ-Automaton')], { connectedAt: 2 })]);
    expect(asked).toHaveLength(2);
  });

  it('starts no closed automaton while a run goes on, and reads it once the run ends', () => {
    preloadAccounts([client([entry('ZZZ-Automaton')], { run: RUNNING })]);
    expect(asked).toEqual([]);
    preloadAccounts([client([entry('ZZZ-Automaton')], { run: { state: 'idle' } })]);
    expect(asked).toEqual(['ZZZ-Automaton']);
  });

  it('reads the automaton that ran again, and only that one, keeping the old list meanwhile', async () => {
    const both = [entry('ZZZ-Automaton', IDLE), entry('Genshin-Automaton', IDLE)];
    preloadAccounts([client(both)]);
    await vi.waitFor(() => expect(hasSeveralAccounts('pc', 'ZZZ-Automaton')).toBe(true));
    preloadAccounts([client(both, { run: RUNNING })]);
    accounts = [{ id: '0', name: 'Main' }];
    preloadAccounts([client(both, { run: { state: 'idle' } })]);
    expect(asked).toEqual(['ZZZ-Automaton', 'Genshin-Automaton', 'ZZZ-Automaton']);
    expect(hasSeveralAccounts('pc', 'ZZZ-Automaton')).toBe(true);
    await vi.waitFor(() => expect(hasSeveralAccounts('pc', 'ZZZ-Automaton')).toBe(false));
  });
});
