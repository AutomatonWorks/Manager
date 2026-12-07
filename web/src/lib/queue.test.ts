import { describe, expect, it } from 'vitest';
import type { AutomatonEntry } from './api';
import type { QueueStep } from './dashboardState.svelte';
import { effectiveFinish, finishConfirmation, finishOptions, finishShort, finishWarning } from './finish';
import { moveStep, queueModeOptions, stepMode, stepStageTarget, withMode } from './queueSteps';

const ENTRY: AutomatonEntry = {
  id: 'Test-Automaton',
  status: { state: 'closed' },
  manifest: {
    app: 'Test-Automaton',
    appVersion: '1.0.0',
    commonsVersion: '2.0.0',
    launchModes: [
      { key: 'launch_menu', label: 'Launch menu', needsStage: false, endsInGame: true },
      { key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false },
      { key: 'everything', label: 'Do everything', needsStage: true, endsInGame: false },
    ],
    macros: [],
    remoteOps: ['status', 'launch'],
    remoteSettings: {},
    locks: [],
  },
};

function step(mode: string, extra: Partial<QueueStep> = {}): QueueStep {
  return { automaton: 'Test-Automaton', mode, onFinish: 'none', ...extra };
}

describe('the end action', () => {
  it('reads short in the queue and shows an unknown value as it is', () => {
    expect(finishShort('minimize')).toBe('Minimize');
    expect(finishShort(undefined)).toBe('Do nothing');
    expect(finishShort('explode')).toBe('explode');
  });

  it('asks only before what cannot be undone, once per kind', () => {
    expect(finishWarning('minimize')).toBe('');
    expect(finishConfirmation([{ onFinish: 'none' }, { onFinish: 'minimize' }], 'Desk')).toBe('');
    expect(finishConfirmation([{ onFinish: 'close' }, { onFinish: 'close' }, { onFinish: 'sleep' }], 'Desk')).toBe(
      'When this finishes it will close the game and put the PC to sleep on Desk.',
    );
  });

  it('sleeps the PC only at the end of the queue', () => {
    expect(effectiveFinish('sleep', true)).toBe('sleep');
    expect(effectiveFinish('sleep', false)).toBe('none');
    expect(effectiveFinish('close', false)).toBe('close');
    expect(effectiveFinish(undefined, true)).toBe('none');
    expect(finishOptions(false).map((action) => action.value)).toEqual(['none', 'minimize', 'close']);
    expect(finishOptions(true).map((action) => action.value)).toContain('sleep');
    expect(finishConfirmation([{ onFinish: 'sleep' }, { onFinish: 'none' }], 'Desk')).toBe('');
  });
});

describe('a queued step', () => {
  it('reads as its mode label, and as its key when the automaton no longer has it', () => {
    expect(stepMode(step('dailies'), ENTRY)).toBe('Do dailies');
    expect(stepMode(step('gone'), ENTRY)).toBe('gone');
    expect(stepMode(step(''), ENTRY)).toBe('whatever it has configured');
  });

  it('changes to launch modes only, never the launch menu', () => {
    expect(queueModeOptions(ENTRY)).toEqual([
      {
        label: 'Launch modes',
        options: [
          { value: 'dailies', label: 'Do dailies' },
          { value: 'everything', label: 'Do everything' },
        ],
      },
    ]);
    expect(queueModeOptions(undefined)).toEqual([]);
  });

  it('needs a stage picked for a preset mode, and loses its stage when its mode changes', () => {
    expect(stepStageTarget(step('everything'), ENTRY)?.flow).toBe('preset');
    expect(stepStageTarget(step('dailies'), ENTRY)).toBeNull();
    const staged = step('everything', { label: 'Alpha', preset: { account: '0', values: { Stage: { type: 2, stage: 1 } } } });
    expect(withMode(staged, 'dailies')).toEqual(step('dailies'));
  });

  it('moves without disturbing the others', () => {
    const steps = [step('a'), step('b'), step('c')];
    expect(moveStep(steps, 0, 2).map((entry) => entry.mode)).toEqual(['b', 'c', 'a']);
    expect(moveStep(steps, 2, 0).map((entry) => entry.mode)).toEqual(['c', 'a', 'b']);
    expect(steps.map((entry) => entry.mode)).toEqual(['a', 'b', 'c']);
  });
});
