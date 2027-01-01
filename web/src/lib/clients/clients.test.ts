import { describe, expect, it } from 'vitest';
import type { AutomatonEntry, Manifest } from '../api';
import { badgeClass, badgeTip, closeGameTitle, closeOptions, liveGames, missingAutomatons } from './clientBadges';
import { automatonLabels, canPick, clientsCount, gameOpenOf, runData, runOptions, settingsBlock, stageTarget, statePill } from './clients';
import { testClient as client } from './testClient';
import { runFacts } from '../runs/commands/runFacts';

function manifest(overrides: Partial<Manifest> = {}): Manifest {
  return {
    app: 'Test-Automaton',
    appVersion: '1.2.3',
    commonsVersion: '4.5.6',
    launchModes: [
      { key: 'launch_menu', label: 'Launch menu', needsStage: false, endsInGame: true },
      { key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false },
      { key: 'everything', label: 'Do everything', needsStage: true, endsInGame: false },
    ],
    macros: [
      { id: 'claim_mail', label: 'Claim Mail', section: 'Individual macros', needsGui: false, stagePicker: null },
      { id: 'farm', label: 'Farm', section: 'Individual macros', needsGui: true, stagePicker: 'combat' },
      { id: 'all', label: 'All of it', section: '', needsGui: false, stagePicker: null },
      { id: 'watch', label: 'Watch', section: 'Individual macros', needsGui: true, stagePicker: null },
    ],
    remoteOps: ['accounts', 'schema', 'read', 'write', 'status', 'launch', 'macro'],
    remoteSettings: {},
    locks: [],
    ...overrides,
  };
}

function idle(id: string, lastEnd: { status: 'completed' | 'error'; action: string; at: number } | null = null): AutomatonEntry {
  return {
    id,
    status: { state: 'idle', macro: '', step: '', run: null, lastEnd: lastEnd && { runId: 'r', ...lastEnd } },
    manifest: manifest(),
  };
}

function withGame(id: string, state: 'open' | 'stuck' | 'closed', missing = false): AutomatonEntry {
  return { ...idle(id), game: { state, exe: 'D:/Games/Test/TestGame.exe', image: 'TestGame.exe' }, missing };
}

describe('the state pill and the count', () => {
  it('says online, or how long ago an offline PC was seen', () => {
    expect(statePill(client(), 500)).toEqual({ cls: 'online', text: 'online' });
    expect(statePill(client({ online: false, lastSeen: 200 }), 500)).toEqual({ cls: 'offline', text: 'offline - 5m ago' });
    expect(statePill(client({ online: false, hostReachable: true }), 500)).toEqual({ cls: 'pc-on', text: 'PC on - client not running' });
  });

  it('counts the online clients, and says nothing with none', () => {
    expect(clientsCount([])).toBe('');
    expect(clientsCount([client(), client({ clientId: 'c2', online: false })])).toBe('1/2 online');
  });
});

describe('automaton badges', () => {
  it('drop the -Automaton suffix unless two names would read the same', () => {
    expect(automatonLabels([idle('ZZZ-Automaton'), idle('HSR-Automaton')]).get('ZZZ-Automaton')).toBe('ZZZ');
    const clash = automatonLabels([idle('ZZZ-Automaton'), idle('ZZZ-automaton')]);
    expect(clash.get('ZZZ-Automaton')).toBe('ZZZ-Automaton');
  });

  it('are green while the game is open, amber while it is stuck, never lit for an offline PC', () => {
    expect(badgeClass(withGame('A', 'open'), true)).toBe('open');
    expect(badgeClass(withGame('A', 'stuck'), true)).toBe('stuck');
    expect(badgeClass(withGame('A', 'closed'), true)).toBe('');
    expect(badgeClass(withGame('A', 'open'), false)).toBe('');
    expect(badgeClass({ id: 'A', status: { state: 'broken', problem: 'no manifest' } }, true)).toBe('broken');
  });

  it('say which game is watched, both versions, the step running and what is queued', () => {
    const entry = withGame('ZZZ-Automaton', 'open');
    const busy = client({ automatons: [entry], run: { state: 'running', automaton: 'ZZZ-Automaton', step: 2, total: 3 } });
    expect(badgeTip(entry, busy, 2)).toBe(
      'ZZZ-Automaton\nGame open\nD:/Games/Test/TestGame.exe\nv1.2.3 - commons 4.5.6\nRunning - step 2/3\n2 queued',
    );
    expect(badgeTip({ ...entry, game: { state: 'closed', exe: '', image: 'TestGame.exe' } }, client(), 0)).toBe(
      'ZZZ-Automaton\nGame closed\nWatching TestGame.exe\nv1.2.3 - commons 4.5.6',
    );
  });

  it('say when a schedule next runs it, on the same line as what is queued', () => {
    const entry = withGame('ZZZ-Automaton', 'closed');
    const tip = badgeTip(entry, client(), 1, new Date(2026, 4, 1, 9, 0));
    expect(tip.split('\n').at(-1)).toMatch(/^1 queued - next .+ \(manager clock\)$/);
  });

  it('offer to kill a stuck game, and never show an offline PC as running', () => {
    expect(badgeTip(withGame('A', 'stuck'), client(), 0)).toContain('Stuck: process running, no window - click to kill');
    const offline = client({ online: false, automatons: [withGame('A', 'open')] });
    expect(badgeTip(withGame('A', 'open'), offline, 0)).toContain('PC offline: last known automaton');
  });

  it('name the games opened without their automaton, except mid-run or offline', () => {
    const automatons = [withGame('A', 'open', true), withGame('B', 'open')];
    expect(missingAutomatons(client({ automatons }))).toEqual(['A']);
    expect(missingAutomatons(client({ automatons, run: { state: 'running', automaton: 'B', step: 1, total: 1 } }))).toEqual([]);
    expect(missingAutomatons(client({ automatons, online: false }))).toEqual([]);
  });
});

describe('close game', () => {
  it('acts on the games with a live process and says why it is greyed out', () => {
    const live = liveGames(client({ automatons: [withGame('A', 'open'), withGame('B', 'closed'), withGame('C', 'stuck')] }));
    expect(live).toEqual([
      { name: 'A', label: 'A', state: 'open' },
      { name: 'C', label: 'C', state: 'stuck' },
    ]);
    expect(closeGameTitle(false, live)).toBe('This client is offline');
    expect(closeGameTitle(true, [])).toBe('No game is open');
    expect(closeGameTitle(true, live)).toBe('Pick which of the open games to close');
    expect(closeGameTitle(true, [live[1]])).toBe("Kill C's stuck process");
  });

  it('offers the games by name, and a stuck one as a process to kill', () => {
    const live = liveGames(client({ automatons: [withGame('Genshin-Automaton', 'open'), withGame('HSR-Automaton', 'stuck')] }));
    expect(closeOptions(live)).toEqual([
      { value: 'Genshin-Automaton', label: 'Genshin Impact', action: 'Close', danger: false },
      { value: 'HSR-Automaton', label: 'Honkai: Star Rail (stuck)', action: 'Kill process', danger: true },
    ]);
  });

  it('keeps the ids when two games would read the same', () => {
    const live = liveGames(client({ automatons: [withGame('Test', 'open'), withGame('Test-Automaton', 'open')] }));
    expect(closeOptions(live).map((option) => option.label)).toEqual(['Test', 'Test-Automaton']);
  });
});

describe('run facts', () => {
  it('keeps progress visible during a manual wait', () => {
    const paused = client({ run: { state: 'running', automaton: 'A', step: 2, total: 4, waitingForUser: true } });
    expect(runFacts(paused, 1000)[0]).toMatchObject({ cls: 'run-live', text: 'Waiting for user - step 2/4', progress: 50 });
  });

  it('show the step of how many, the progress and the start on this clock', () => {
    const busy = client({ run: { state: 'running', automaton: 'ZZZ-Automaton', step: 2, total: 4 }, runAge: 30 });
    expect(runFacts(busy, 1000)).toEqual([
      { label: 'Run', cls: 'run-live', automaton: 'ZZZ-Automaton', text: 'step 2/4', startedAt: 970, progress: 50 },
    ]);
    const single = client({ run: { state: 'running', automaton: 'A', step: 1, total: 1 }, runAge: 0 });
    expect(runFacts(single, 1000)[0]).toMatchObject({ text: 'in progress', progress: null });
  });

  it('say how the last run ended and why', () => {
    expect(runFacts(client({ run: { state: 'idle', outcome: 'completed', reason: '' } }), 0)).toEqual([
      { label: 'Last run', cls: 'run-done', automaton: '', text: 'completed', startedAt: null, progress: null },
    ]);
    const halted = client({ run: { state: 'idle', outcome: 'halted', reason: 'A: timed out' } });
    expect(runFacts(halted, 0)[0]).toMatchObject({ cls: 'run-halted', text: 'halted (A: timed out)' });
  });

  it('say nothing before any run, or for an offline PC', () => {
    expect(runFacts(client({ run: { state: 'idle' } }), 0)).toEqual([]);
    expect(runFacts(client({ online: false }), 0)).toEqual([]);
  });
});

describe('the run picker', () => {
  const groups = runOptions(manifest());

  it('lists the launch modes in order without the launch menu, then the macros by section', () => {
    expect(groups.map((group) => group.label)).toEqual(['Launch modes', 'Individual macros', 'Macros']);
    expect(groups[0].options.map((option) => option.value)).toEqual(['mode:dailies', 'mode:everything']);
  });

  it('leaves out a macro that opens a window on the PC and has no stage picker', () => {
    expect(groups[1].options.map((option) => option.value)).not.toContain('macro:watch');
    expect(canPick(groups, 'macro:watch')).toBe(false);
    expect(canPick(groups, 'macro:claim_mail')).toBe(true);
  });

  it('offers a macro that opens a window on the PC but has a stage picker, as it is', () => {
    const farm = groups[1].options.find((option) => option.value === 'macro:farm');
    expect(farm).toEqual({ value: 'macro:farm', label: 'Farm' });
    expect(canPick(groups, 'macro:farm')).toBe(true);
  });

  it('leaves out a macro whose picker this Manager does not know', () => {
    const odd = runOptions(
      manifest({ macros: [{ id: 'odd', label: 'Odd', section: 'S', needsGui: true, stagePicker: 'grid' }] }),
    );
    expect(canPick(odd, 'macro:odd')).toBe(false);
  });

  it('sends modes and macros by key and id', () => {
    expect(runData('ZZZ-Automaton', 'mode:dailies')).toEqual({ automaton: 'ZZZ-Automaton', mode: 'dailies' });
    expect(runData('ZZZ-Automaton', 'macro:claim_mail')).toEqual({ automaton: 'ZZZ-Automaton', macro: 'claim_mail' });
    expect(runData('ZZZ-Automaton', '')).toBeNull();
  });

  it('offers nothing without a manifest', () => {
    expect(runOptions(undefined)).toEqual([]);
  });

  it('offers the macros while the game is open and the launch modes while it is closed', () => {
    expect(runOptions(manifest(), true).map((group) => group.label)).toEqual(['Individual macros', 'Macros']);
    expect(runOptions(manifest(), false).map((group) => group.label)).toEqual(['Launch modes']);
    expect(gameOpenOf(withGame('A', 'open'))).toBe(true);
    expect(gameOpenOf(withGame('A', 'stuck'))).toBe(false);
    expect(gameOpenOf({ ...idle('A'), game: { state: 'closed', exe: '', image: '' } })).toBeNull();
    expect(gameOpenOf(idle('A'))).toBeNull();
  });
});

describe('which stage modal a run opens', () => {
  it('opens the preset flow for a launch mode that needs a stage, by key', () => {
    expect(stageTarget(manifest(), 'mode:everything')).toEqual({ flow: 'preset', key: 'everything', label: 'Do everything', modal: 'zzz' });
    expect(stageTarget(manifest(), 'mode:dailies')).toBeNull();
  });

  it('opens the macro flow its stage picker names, by id', () => {
    expect(stageTarget(manifest(), 'macro:farm')).toEqual({ flow: 'combat', key: 'farm', label: 'Farm', modal: 'zzz' });
    expect(stageTarget(manifest(), 'macro:claim_mail')).toBeNull();
    expect(stageTarget(manifest(), 'macro:missing')).toBeNull();
  });

  it('falls back to the preset picker alone for an automaton with no stage macros', () => {
    const preset = manifest({ macros: [{ id: 'claim', label: 'Claim', section: 'S', needsGui: false, stagePicker: null }] });
    expect(stageTarget(preset, 'mode:everything')?.modal).toBe('preset');
  });

  it('opens the HSR modal for its launch modes and macros', () => {
    const hsr = manifest({ app: 'HSR-Automaton' });
    expect(stageTarget(hsr, 'mode:everything')?.modal).toBe('hsr');
    expect(stageTarget(hsr, 'macro:farm')).toEqual({ flow: 'combat', key: 'farm', label: 'Farm', modal: 'hsr' });
  });

  it('opens nothing without a manifest', () => {
    expect(stageTarget(undefined, 'mode:everything')).toBeNull();
  });
});

describe('the settings cog', () => {
  it('says why it is greyed out', () => {
    expect(settingsBlock(false, idle('A'))).toBe('This client is offline');
    expect(settingsBlock(true, undefined)).toBe('Pick an automaton first');
    expect(settingsBlock(true, { id: 'A', status: { state: 'broken', problem: 'the exe is missing' } })).toBe('the exe is missing');
    expect(settingsBlock(true, { ...idle('A'), manifest: manifest({ remoteOps: ['status'] }) })).toBe(
      'This automaton has no remote settings',
    );
    expect(settingsBlock(true, idle('A'))).toBe('');
  });
});
