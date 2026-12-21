import { describe, expect, it } from 'vitest';
import type { AutomatonEntry, ClientInfo, GameState } from '../api';
import { exportClient } from './gachaClients';

function automaton(image: string, state: GameState): AutomatonEntry {
  return { id: 'Test-Automaton', status: { state: 'closed' }, game: { state, exe: `D:/Games/${image}`, image } };
}

function client(clientId: string, online: boolean, automatons: AutomatonEntry[]): ClientInfo {
  return {
    clientId, name: `PC ${clientId}`, version: '1.0.0', online, connectedAt: null, lastSeen: 0, automatons, mac: '', ip: '',
    hostReachable: null, run: null, runAge: null,
  };
}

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
