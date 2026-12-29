import { describe, expect, it } from 'vitest';
import type { ClientInfo, ClientUpdate } from '../api';
import type { AutomatonReleases, ServerUpdate } from './updateApi';
import { isNewer, updateLines } from './updates';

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

describe('automaton lines', () => {
  const REPO = 'AutomatonWorks/ZZZ-Automaton';
  const RELEASES: AutomatonReleases = { [REPO]: { version: '3.4.60', url: 'https://example.invalid/3.4.60' } };

  // null means a manifest without releaseRepo: an explicit undefined would fall back to the default
  function withAutomaton(appVersion: string, releaseRepo: string | null = REPO, online = true): ClientInfo {
    const manifest = {
      app: 'ZZZ-Automaton', appVersion, commonsVersion: '2.78.1', releaseRepo: releaseRepo ?? undefined,
      launchModes: [], macros: [],
      remoteOps: [], remoteSettings: {}, locks: [],
    };
    return { ...client(null, online), automatons: [{ id: 'ZZZ-Automaton', status: { state: 'closed' }, manifest }] };
  }

  it('lists an automaton behind its latest release, even on an offline PC, without an Update button', () => {
    const [line] = updateLines(null, [withAutomaton('3.4.53', REPO, false)], RELEASES);
    expect(line.text).toBe('ZZZ-Automaton on Desk PC: 3.4.60 is available');
    expect(line.clientId).toBeNull();
  });

  it('leaves out a dismissed version, on that PC only, until a newer one comes out', () => {
    const behind = [withAutomaton('3.4.53')];
    const [line] = updateLines(null, behind, RELEASES);
    expect(line.automatonUpdate).toEqual({ clientId: 'pc1', automaton: 'ZZZ-Automaton', version: '3.4.60' });

    expect(updateLines(null, behind, RELEASES, { pc1: { 'ZZZ-Automaton': '3.4.60' } })).toEqual([]);
    expect(updateLines(null, behind, RELEASES, { pc1: { 'ZZZ-Automaton': '3.4.59' } })).toHaveLength(1);
    expect(updateLines(null, behind, RELEASES, { pc2: { 'ZZZ-Automaton': '3.4.60' } })).toHaveLength(1);
  });

  it('has nothing for an up-to-date automaton, no repo, an unknown repo or no releases', () => {
    expect(updateLines(null, [withAutomaton('3.4.60')], RELEASES)).toEqual([]);
    expect(updateLines(null, [withAutomaton('3.4.53', null)], RELEASES)).toEqual([]);
    expect(updateLines(null, [withAutomaton('3.4.53', 'AutomatonWorks/Unknown')], RELEASES)).toEqual([]);
    expect(updateLines(null, [withAutomaton('3.4.53')], null)).toEqual([]);
  });
});

describe('isNewer', () => {
  it('compares number by number', () => {
    expect(isNewer('3.4.60', '3.4.53')).toBe(true);
    expect(isNewer('3.10.0', '3.9.99')).toBe(true);
    expect(isNewer('v3.4.1', '3.4')).toBe(true);
    expect(isNewer('3.4.53', '3.4.53')).toBe(false);
    expect(isNewer('latest', '3.4.53')).toBe(false);
  });
});
