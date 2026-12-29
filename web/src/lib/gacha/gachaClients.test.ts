import { describe, expect, it } from 'vitest';
import type { AutomatonEntry, ClientInfo, GameState } from '../api';
import { exportClient, gameLauncher } from './gachaClients';

function automaton(image: string, state: GameState): AutomatonEntry {
  return { id: 'Test-Automaton', status: { state: 'closed' }, game: { state, exe: `D:/Games/${image}`, image } };
}

function client(clientId: string, online: boolean, automatons: AutomatonEntry[]): ClientInfo {
  return {
    clientId, name: `PC ${clientId}`, version: '1.0.0', online, connectedAt: null, lastSeen: 0, automatons, mac: '', ip: '',
    hostReachable: null, run: null, runAge: null,
  };
}

function withModes(entry: AutomatonEntry, id: string, modes: string[]): AutomatonEntry {
  const launchModes = modes.map((key) => ({ key, label: key, needsStage: false, endsInGame: true }));
  return {
    ...entry, id,
    manifest: { app: id, appVersion: '1.0.0', commonsVersion: '1.0.0', launchModes, macros: [], remoteOps: [], remoteSettings: {}, locks: [] },
  };
}

describe('gameLauncher', () => {
  const genshin = withModes(automaton('GenshinImpact.exe', 'closed'), 'Genshin-Automaton', ['open_game', 'log_in', 'dailies']);
  const zzz = withModes(automaton('ZenlessZoneZero.exe', 'closed'), 'ZZZ-Automaton', ['log_in']);
  const hsr = withModes(automaton('StarRail.exe', 'closed'), 'HSR-Automaton', ['log_in']);

  it.each([['genshin', 'Genshin-Automaton'], ['zzz', 'ZZZ-Automaton'], ['hsr', 'HSR-Automaton']])(
    'opens %s with its own automaton', (game, id) => {
      expect(gameLauncher(client('a', true, [genshin, zzz, hsr]), game)?.id).toBe(id);
    });

  it('is null when the automaton cannot log in', () => {
    const noMode = withModes(automaton('StarRail.exe', 'closed'), 'HSR-Automaton', ['dailies']);
    expect(gameLauncher(client('a', true, [noMode, zzz]), 'hsr')).toBeNull();
    expect(gameLauncher(client('a', true, [automaton('StarRail.exe', 'closed')]), 'hsr')).toBeNull();
  });
});

describe('exportClient', () => {
  it('takes the PC where the game is open over one where it is closed', () => {
    const closed = client('a', true, [automaton('StarRail.exe', 'closed')]);
    const open = client('b', true, [automaton('StarRail.exe', 'open')]);
    expect(exportClient([closed, open], 'hsr')).toEqual({ client: open, gameOpen: true });
  });

  it('names a PC with the game closed, so the dashboard can say it is not running', () => {
    const closed = client('a', true, [automaton('ZenlessZoneZero.exe', 'closed')]);
    expect(exportClient([closed], 'zzz')).toEqual({ client: closed, gameOpen: false });
  });

  it('knows the mainland Genshin client and ignores the case of the exe name', () => {
    const mainland = client('a', true, [automaton('YUANSHEN.EXE', 'open')]);
    expect(exportClient([mainland], 'genshin').gameOpen).toBe(true);
  });

  it('skips offline PCs, other games and a stuck game', () => {
    const offline = client('a', false, [automaton('StarRail.exe', 'open')]);
    const other = client('b', true, [automaton('GenshinImpact.exe', 'open')]);
    const stuck = client('c', true, [automaton('StarRail.exe', 'stuck')]);
    expect(exportClient([offline, other], 'hsr')).toEqual({ client: null, gameOpen: false });
    expect(exportClient([offline, other, stuck], 'hsr')).toEqual({ client: stuck, gameOpen: false });
  });

  it('a client that predates game presence never plays the game', () => {
    const old = client('a', true, [{ id: 'Test-Automaton', status: { state: 'closed' } }]);
    expect(exportClient([old], 'hsr').client).toBeNull();
  });
});
