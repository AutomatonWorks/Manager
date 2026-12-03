import { describe, expect, it } from 'vitest';
import type { AutomatonEntry, ClientInfo, Manifest } from './api';
import {
  automatonLabels,
  badgeClass,
  badgeTip,
  canPick,
  clientsCount,
  runData,
  runFacts,
  runOptions,
  settingsBlock,
  stageTarget,
  statePill,
} from './clients';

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

function running(id: string): AutomatonEntry {
  return {
    id,
    status: {
      state: 'running',
      macro: 'Do dailies',
      step: 'Claim mail',
      run: { id: 'r1', kind: 'launch', target: 'dailies', startedAt: 1000, endedAt: null },
      lastEnd: null,
    },
    manifest: manifest(),
  };
}

function client(overrides: Partial<ClientInfo> = {}): ClientInfo {
  return {
    clientId: 'c1',
    name: 'Desk',
    version: '0.66.3',
    online: true,
    connectedAt: 100,
    lastSeen: 100,
    automatons: [],
    ...overrides,
  };
}

describe('the state pill and the count', () => {
  it('says online, or how long ago an offline PC was seen', () => {
    expect(statePill(client(), 500)).toEqual({ cls: 'online', text: 'online' });
    expect(statePill(client({ online: false, lastSeen: 200 }), 500)).toEqual({ cls: 'offline', text: 'offline - 5m ago' });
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

  it('are green while the automaton is open, never for an offline PC', () => {
    expect(badgeClass(idle('A'), true)).toBe('open');
    expect(badgeClass(idle('A'), false)).toBe('');
    expect(badgeClass({ id: 'A', status: { state: 'closed' } }, true)).toBe('');
    expect(badgeClass({ id: 'A', status: { state: 'broken', problem: 'no manifest' } }, true)).toBe('broken');
  });

  it('show both versions and what runs in the bubble', () => {
    const tip = badgeTip(running('ZZZ-Automaton'), true);
    expect(tip).toBe('ZZZ-Automaton\nAutomaton open\nv1.2.3 - commons 4.5.6\nRunning - Do dailies - Claim mail');
  });

  it('never show an offline PC as running', () => {
    expect(badgeTip(running('ZZZ-Automaton'), false)).not.toContain('Running');
  });
});

describe('run facts', () => {
  it('list the runs in progress with their start', () => {
    const facts = runFacts(client({ automatons: [running('ZZZ-Automaton'), idle('HSR-Automaton')] }));
    expect(facts).toEqual([
      { label: 'Run', cls: 'run-live', automaton: 'ZZZ-Automaton', text: 'Do dailies - Claim mail', startedAt: 1000 },
    ]);
  });

  it('fall back to the latest run that ended', () => {
    const facts = runFacts(
      client({
        automatons: [
          idle('A', { status: 'completed', action: '', at: 10 }),
          idle('B', { status: 'error', action: 'close', at: 20 }),
        ],
      }),
    );
    expect(facts).toEqual([{ label: 'Last run', cls: 'run-halted', automaton: 'B', text: 'error (close)', startedAt: null }]);
  });

  it('say nothing for an offline PC', () => {
    expect(runFacts(client({ online: false, automatons: [running('A')] }))).toEqual([]);
  });
});

describe('the run picker', () => {
  const groups = runOptions(manifest());

  it('lists the launch modes in order without the launch menu, then the macros by section', () => {
    expect(groups.map((group) => group.label)).toEqual(['Launch modes', 'Individual macros', 'Macros']);
    expect(groups[0].options.map((option) => option.value)).toEqual(['mode:dailies', 'mode:everything']);
  });

  it('disables a macro that needs someone at the PC and says why', () => {
    const watch = groups[1].options.find((option) => option.value === 'macro:watch');
    expect(watch).toEqual({ value: 'macro:watch', label: 'Watch (needs someone at the PC)', disabled: true });
    expect(canPick(groups, 'macro:watch')).toBe(false);
    expect(canPick(groups, 'macro:claim_mail')).toBe(true);
  });

  it('enables a macro that needs someone at the PC but has a stage picker, as it is', () => {
    const farm = groups[1].options.find((option) => option.value === 'macro:farm');
    expect(farm).toEqual({ value: 'macro:farm', label: 'Farm', disabled: false });
    expect(canPick(groups, 'macro:farm')).toBe(true);
  });

  it('keeps a picker this Manager does not know disabled', () => {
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
});

describe('which stage modal a run opens', () => {
  it('opens the preset flow for a launch mode that needs a stage, by key', () => {
    expect(stageTarget(manifest(), 'mode:everything')).toEqual({ flow: 'preset', key: 'everything', label: 'Do everything', amountPicker: true });
    expect(stageTarget(manifest(), 'mode:dailies')).toBeNull();
  });

  it('opens the macro flow its stage picker names, by id', () => {
    expect(stageTarget(manifest(), 'macro:farm')).toEqual({ flow: 'combat', key: 'farm', label: 'Farm', amountPicker: true });
    expect(stageTarget(manifest(), 'macro:claim_mail')).toBeNull();
    expect(stageTarget(manifest(), 'macro:missing')).toBeNull();
  });

  it('falls back to the preset picker alone for an automaton with no stage macros', () => {
    const preset = manifest({ macros: [{ id: 'claim', label: 'Claim', section: 'S', needsGui: false, stagePicker: null }] });
    expect(stageTarget(preset, 'mode:everything')?.amountPicker).toBe(false);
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
