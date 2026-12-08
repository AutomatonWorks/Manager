import { describe, expect, it } from 'vitest';
import type { ClientInfo, ClientUpdate } from './api';
import type { ServerUpdate } from './updateApi';
import { updateLines } from './updates';

function client(update: ClientUpdate | null | undefined, online = true): ClientInfo {
  return {
    clientId: 'pc1', name: 'Desk PC', version: '0.66.151', online, connectedAt: null, lastSeen: 0, automatons: [],
    mac: '', ip: '', hostReachable: null, run: null, runAge: null, update,
  };
}

const IMAGE: ServerUpdate = { current: '0.66.151', latest: '0.66.160', available: true, kind: 'image' };

describe('updateLines', () => {
  it('has nothing when nothing is newer', () => {
    expect(updateLines(null, [client(null), client(undefined)])).toEqual([]);
    expect(updateLines({ ...IMAGE, available: false }, [])).toEqual([]);
  });

  it('says a container server is behind', () => {
    const [line] = updateLines(IMAGE, []);
    expect(line.text).toBe('Automaton Manager 0.66.160 is available');
    expect(line.body).toContain('This server runs 0.66.151.');
    expect(line.clientId).toBeNull();
  });

  it('ignores a server that is not a container', () => {
    expect(updateLines({ ...IMAGE, kind: 'none' }, [])).toEqual([]);
  });

  it('lists an online PC with its own version', () => {
    const [line] = updateLines(null, [client({ available: '0.66.160', state: 'idle' })]);
    expect(line.text).toBe('Desk PC: 0.66.160 is available (has 0.66.151)');
    expect(line.clientId).toBe('pc1');
    expect(line.downloading).toBe(false);
  });

  it('skips an offline PC', () => {
    expect(updateLines(null, [client({ available: '0.66.160', state: 'idle' }, false)])).toEqual([]);
  });

  it('reports downloading and failed states', () => {
    const [busy] = updateLines(null, [client({ available: '0.66.160', state: 'downloading' })]);
    expect(busy.downloading).toBe(true);
    const [failed] = updateLines(null, [client({ available: '0.66.160', state: 'failed', error: 'No space left' })]);
    expect(failed.error).toBe('No space left');
    expect(failed.downloading).toBe(false);
  });

  it('puts the server line first', () => {
    const lines = updateLines(IMAGE, [client({ available: '0.66.160', state: 'idle' })]);
    expect(lines.map((line) => line.id)).toEqual(['server', 'pc1']);
  });
});
