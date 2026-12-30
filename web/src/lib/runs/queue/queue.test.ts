import { describe, expect, it } from 'vitest';
import type { AutomatonEntry } from '../../api';
import type { QueueStep } from '../../dashboard/dashboardState.svelte';
import { effectiveFinish, finishConfirmation, finishOptions, finishShort, finishWarning } from '../commands/finish';
import {
  endsBlock,
  isLastStep,
  moveStep,
  queueFinishOptions,
  queueModeOptions,
  queueProblem,
  removeStep,
  replaceStep,
  stepFinish,
  stepMode,
  stepNumber,
  stepStageTarget,
  stepsToSend,
  toggleStep,
  withMode,
  withQueueFinish,
} from './queueSteps';

const ENTRY: AutomatonEntry = {
  id: 'Test-Automaton',
  status: { state: 'closed' },
  manifest: {
    app: 'Test-Automaton',
    appVersion: '1.0.0',
    commonsVersion: '2.0.0',
    launchModes: [
      { key: 'launch_menu', label: 'Launch menu', needsStage: false, endsInGame: true },
      { key: 'open_game', label: 'Open the game', needsStage: false, endsInGame: true },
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

it('preserves independent account targets through edits and refuses unsupported modes', () => {
  const alt = step('everything', { account: '4', accountName: 'Alt' });
  const steps = [withMode(alt, 'dailies', ENTRY), step('dailies', { account: '0' })];
  expect(queueProblem(steps, [ENTRY])).toContain('verified account switching');
  const supported = { ...ENTRY, manifest: { ...ENTRY.manifest!, accountModes: ['dailies'] } };
  expect(queueProblem(steps, [supported])).toBe('');
  expect(stepsToSend(steps, [supported]).map((item) => item.account)).toEqual(['4', '0']);
});

it('never leaves the account open in a game with several', () => {
  const entry = { ...ENTRY, manifest: { ...ENTRY.manifest!, accountModes: ['dailies'] } };
  const afterAnAlt = [step('dailies', { account: '4' }), step('dailies')];
  expect(queueProblem(afterAnAlt, [entry])).toBe('Step 2 needs an account: choose one first');
  expect(queueProblem([step('dailies')], [entry], () => true)).toBe('Step 1 needs an account: choose one first');
  expect(queueProblem([step('dailies')], [entry])).toBe('');
  expect(queueProblem([step('open_game')], [entry], () => true)).toBe('');
  expect(withMode(afterAnAlt[0], 'open_game', entry).account).toBeUndefined();
});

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

describe('waiting between steps', () => {
  it('offers a wait within a game and before another game, never at the end of the run', () => {
    expect(queueFinishOptions(false, false, false).map((item) => item.value)).toEqual(['continue', 'wait']);
    expect(queueFinishOptions(true, false, false).map((item) => item.value)).toEqual(['none', 'minimize', 'close', 'wait']);
    expect(queueFinishOptions(true, true, true).map((item) => item.value)).toEqual(['none', 'minimize', 'sleep']);
  });

  it('requires an overworld check only when the wait will run', () => {
    const first = withQueueFinish(step('dailies'), 'wait', false);
    expect(queueProblem([first], [ENTRY])).toBe('');
    expect(queueProblem([first, step('open_game')], [ENTRY])).toContain('supports Wait for user');
  });

  it('keeps waits on their own steps when the game end action moves', () => {
    const first = withQueueFinish(step('dailies', { account: '1' }), 'wait', false);
    const second = step('dailies', { account: '2', onFinish: 'close' });
    const other = step('dailies', { automaton: 'Other-Automaton' });
    const moved = moveStep([first, second, other], 1, 0);
    expect(stepsToSend(moved, [ENTRY])).toEqual([
      step('dailies', { account: '2' }), first, other,
    ]);
    expect(withMode(first, 'open_game', ENTRY).waitForUser).toBe(true);
    expect(withQueueFinish(first, 'continue', false)).toEqual(step('dailies', { account: '1' }));
  });

  it('does not wait without a successor and restores the wait when re-enabled', () => {
    const first = withQueueFinish(step('dailies', { onFinish: 'close' }), 'wait', true);
    const other = step('dailies', { automaton: 'Other-Automaton' });
    expect(first.onFinish).toBe('none');
    const off = toggleStep([first, other], 1);
    expect(stepsToSend(off, [ENTRY])).toEqual([step('dailies')]);
    expect(stepsToSend(toggleStep(off, 1), [ENTRY])).toEqual([first, other]);
    expect(withQueueFinish(first, 'none', true)).toEqual(step('dailies'));
  });
});

describe('a queued step', () => {
  it('reads as its mode label, and as its key when the automaton no longer has it', () => {
    expect(stepMode(step('dailies'), ENTRY)).toBe('Do dailies');
    expect(stepMode(step('gone'), ENTRY)).toBe('gone');
  });

  it('changes to launch modes only, never the launch menu', () => {
    expect(queueModeOptions(ENTRY)).toEqual([
      {
        label: 'Launch modes',
        options: [
          { value: 'open_game', label: 'Open the game' },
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
    expect(withMode(staged, 'dailies', ENTRY)).toEqual(step('dailies'));
  });

  it('never closes the game after a mode that ends in it, but still minimizes or sleeps', () => {
    expect(withMode(step('dailies', { onFinish: 'close' }), 'open_game', ENTRY).onFinish).toBe('none');
    expect(withMode(step('dailies', { onFinish: 'minimize' }), 'open_game', ENTRY).onFinish).toBe('minimize');
    expect(withMode(step('open_game', { onFinish: 'none' }), 'dailies', ENTRY).onFinish).toBe('none');
    expect(stepFinish(step('open_game', { onFinish: 'minimize' }), ENTRY, false)).toBe('minimize');
    expect(stepFinish(step('open_game', { onFinish: 'close' }), ENTRY, false)).toBe('none');
    expect(stepFinish(step('open_game', { onFinish: 'sleep' }), ENTRY, true)).toBe('sleep');
    expect(stepFinish(step('dailies', { onFinish: 'minimize' }), ENTRY, false)).toBe('minimize');
    expect(stepFinish(step('dailies', { onFinish: 'sleep' }), ENTRY, false)).toBe('none');
    expect(finishOptions(true, true).map((action) => action.value)).toEqual(['none', 'minimize', 'sleep']);
  });

  it('cannot run until every preset mode has its stage', () => {
    const preset = { account: '0', values: { Stage: { type: 2, stage: 1 } } };
    expect(queueProblem([step('dailies'), step('everything')], [ENTRY])).toBe('Step 2 needs a stage: pick one first');
    expect(queueProblem([step('dailies'), step('everything', { label: 'Alpha', preset })], [ENTRY])).toBe('');
  });

  it('is sent with the end action it will really get', () => {
    const sent = stepsToSend([step('open_game', { onFinish: 'close' }), step('dailies', { onFinish: 'sleep' }), step('dailies', { onFinish: 'sleep' })], [ENTRY]);
    expect(sent.map((entry) => entry.onFinish)).toEqual(['none', 'none', 'sleep']);
  });

  it('leaves the end action to the last step of its game in a row', () => {
    const other = step('dailies', { automaton: 'Other-Automaton', onFinish: 'minimize' });
    const steps = [step('dailies', { onFinish: 'close' }), step('dailies', { onFinish: 'close' }), other, step('dailies', { onFinish: 'close' })];
    expect(steps.map((_step, index) => endsBlock(steps, index))).toEqual([false, true, true, true]);
    expect(stepsToSend(steps, [ENTRY]).map((item) => item.onFinish)).toEqual(['none', 'close', 'minimize', 'close']);
  });

  it('keeps the end action with the game when its last step moves or goes', () => {
    const steps = [step('dailies', { account: '1' }), step('dailies', { account: '2', onFinish: 'close' })];
    const moved = stepsToSend(moveStep(steps, 1, 0), [ENTRY]);
    expect(moved.map((item) => [item.account, item.onFinish])).toEqual([['2', 'none'], ['1', 'close']]);
    expect(removeStep(steps, 1).map((item) => [item.account, item.onFinish])).toEqual([['1', 'close']]);
    expect(steps[0].onFinish).toBe('none');
  });

  it('moves without disturbing the others', () => {
    const steps = [step('a'), step('b'), step('c')];
    expect(moveStep(steps, 0, 2).map((entry) => entry.mode)).toEqual(['b', 'c', 'a']);
    expect(moveStep(steps, 2, 0).map((entry) => entry.mode)).toEqual(['c', 'a', 'b']);
    expect(steps.map((entry) => entry.mode)).toEqual(['a', 'b', 'c']);
  });
});

describe('a disabled step', () => {
  const other = step('dailies', { automaton: 'Other-Automaton', onFinish: 'minimize' });

  it('is never sent, and the numbers and the last step count only the others', () => {
    const steps = [step('dailies'), { ...other, disabled: true }, step('open_game'), step('dailies', { disabled: true })];
    expect(steps.map((_step, index) => stepNumber(steps, index))).toEqual([1, null, 2, null]);
    expect(steps.map((_step, index) => isLastStep(steps, index))).toEqual([false, false, true, false]);
    expect(steps.map((_step, index) => endsBlock(steps, index))).toEqual([false, false, true, false]);
    expect(stepsToSend(steps, [ENTRY]).map((item) => item.mode)).toEqual(['dailies', 'open_game']);
  });

  it('hands its end action to the step before it in the same game, and keeps its own for later', () => {
    const steps = [step('dailies', { account: '1' }), step('dailies', { account: '2', onFinish: 'close' }), other];
    const off = toggleStep(steps, 1);
    expect(stepsToSend(off, [ENTRY]).map((item) => [item.account, item.onFinish])).toEqual([['1', 'close'], [undefined, 'minimize']]);
    expect(off[1]).toEqual({ ...steps[1], disabled: true });
    expect(stepsToSend(toggleStep(off, 1), [ENTRY])).toEqual(stepsToSend(steps, [ENTRY]));
  });

  it('is no obstacle for the others, but a queue with every step off cannot run', () => {
    const noStage = step('everything', { disabled: true });
    expect(queueProblem([noStage, step('dailies')], [ENTRY])).toBe('');
    expect(queueProblem([noStage, step('dailies'), step('everything')], [ENTRY])).toBe('Step 2 needs a stage: pick one first');
    expect(queueProblem([noStage], [ENTRY])).toBe('Every step is off');
    expect(queueProblem([], [ENTRY])).toBe('');
  });

  it('stays off when it is edited or moved', () => {
    const steps = [step('dailies', { disabled: true }), step('open_game')];
    expect(replaceStep(steps, 0, withMode(steps[0], 'open_game', ENTRY))[0]).toEqual(step('open_game', { disabled: true }));
    expect(moveStep(steps, 0, 1)[1].disabled).toBe(true);
  });
});
