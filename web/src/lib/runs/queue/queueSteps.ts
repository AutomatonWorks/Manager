/* One queued step as the Queue tab shows and edits it (Ultra's ui/steprow.js, the logic half): what its mode reads
   as, the modes it may change to, the end actions that make sense for it, and whether it still needs a stage picked
   before it can run. No DOM here. */

import type { AutomatonEntry } from '../../api';
import { LAUNCH_MENU_KEY, modeValue, stageTarget, type PickerGroup, type StageTarget } from '../../clients/clients';
import type { QueueStep } from '../../dashboard/dashboardState.svelte';
import { effectiveFinish, inGameFinish } from '../commands/finish';

/** Why + Queue (and scheduling) refuses a macro: the automaton does not open the game for one. */
export const MACRO_ONLY_NOW = 'Macros need the game already open, so they can only be run now';
export const CHOOSE_ACCOUNT = 'Choose an account first';
export const QUEUE_TITLE = 'Add this automaton+mode to a queue that runs back to back';

export function entryOf(step: QueueStep, automatons: AutomatonEntry[]): AutomatonEntry | undefined {
  return automatons.find((entry) => entry.id === step.automaton);
}

/** The mode as the automaton describes it, never as the key it travels as. */
export function stepMode(step: QueueStep, entry: AutomatonEntry | undefined): string {
  return entry?.manifest?.launchModes.find((mode) => mode.key === step.mode)?.label ?? step.mode;
}

/** A mode that leaves the player in the game on purpose: closing the game would undo it. */
export function endsInGame(mode: string, entry: AutomatonEntry | undefined): boolean {
  return entry?.manifest?.launchModes.find((candidate) => candidate.key === mode)?.endsInGame ?? false;
}

/** Steps of one game in a row share its end action, and only the last of them takes it: the ones before leave the
    game open for the next account or mode. */
export function endsBlock(steps: QueueStep[], index: number): boolean {
  return steps[index + 1]?.automaton !== steps[index].automaton;
}

/** Every step with its block's end action, so it stays with the game whichever step ends up last. */
function withBlockFinish(steps: QueueStep[]): QueueStep[] {
  const shared = [...steps];
  for (let index = shared.length - 2; index >= 0; index -= 1) {
    if (!endsBlock(shared, index)) {
      shared[index] = { ...shared[index], onFinish: shared[index + 1].onFinish };
    }
  }
  return shared;
}

/** What really happens to the game after this step: never a close for a mode that ends in the game, and sleep only
    at the end of the queue (the agent reads it the same way, RunSteps.WithFinishRules and StepRunner.EndAction). */
export function stepFinish(step: QueueStep, entry: AutomatonEntry | undefined, last: boolean): string {
  return effectiveFinish(inGameFinish(step.onFinish, endsInGame(step.mode, entry)), last);
}

/** Launch modes only: macros are offered in the Run tab, which dispatches straight away. */
export function queueModeOptions(entry: AutomatonEntry | undefined): PickerGroup[] {
  const options = (entry?.manifest?.launchModes ?? [])
    .filter((mode) => mode.key !== LAUNCH_MENU_KEY)
    .map((mode) => ({ value: mode.key, label: mode.label }));
  return options.length > 0 ? [{ label: 'Launch modes', options }] : [];
}

/** The stage modal this step needs, or null when it needs none. */
export function stepStageTarget(step: QueueStep, entry: AutomatonEntry | undefined): StageTarget | null {
  return stageTarget(entry?.manifest, modeValue(step.mode));
}

/** The mode logs an account in and can be told which one. */
export function usesAccountMode(mode: string, entry: AutomatonEntry | undefined): boolean {
  return entry?.manifest?.accountModes?.includes(mode) ?? false;
}

/** A step pointed at another mode loses the stage picked for the old one, and a close when the new mode ends in the
    game. */
export function withMode(step: QueueStep, mode: string, entry: AutomatonEntry | undefined): QueueStep {
  const dropsAccount = ((entry?.manifest?.accountModes?.length ?? 0) > 0) && !usesAccountMode(mode, entry);
  const target = step.account && !dropsAccount ? { account: step.account, accountName: step.accountName } : {};
  return { ...target, automaton: step.automaton, mode, onFinish: inGameFinish(step.onFinish, endsInGame(mode, entry)) };
}

/** A mode that farms a stage only runs with the stage picked for it: without one the automaton would spend the
    account's energy on whatever stage it had last. */
export function missingStage(step: QueueStep, entry: AutomatonEntry | undefined): boolean {
  return (stepStageTarget(step, entry) !== null) && (step.preset === undefined);
}

/** Why the steps cannot run (or be scheduled) yet, '' when they can. `hasSeveral` tells whether an automaton has more
    than one account: then a step without one would run on whoever happens to be logged in. */
export function queueProblem(steps: QueueStep[], automatons: AutomatonEntry[], hasSeveral: (automaton: string) => boolean = () => false): string {
  const unnamed = steps.findIndex((step) => !step.account && usesAccountMode(step.mode, entryOf(step, automatons))
    && (hasSeveral(step.automaton) || steps.some((other) => (other.automaton === step.automaton) && !!other.account)));
  if (unnamed >= 0) {
    return `Step ${unnamed + 1} needs an account: choose one first`;
  }
  const unsupported = steps.findIndex((step) => step.account && !usesAccountMode(step.mode, entryOf(step, automatons)));
  if (unsupported >= 0) {
    return `Step ${unsupported + 1} needs verified account switching support for this launch mode`;
  }
  const index = steps.findIndex((step) => missingStage(step, entryOf(step, automatons)));
  return index < 0 ? '' : `Step ${index + 1} needs a stage: pick one first`;
}

/** The steps as they are sent: each one with the end action it will really get. */
export function stepsToSend(steps: QueueStep[], automatons: AutomatonEntry[]): QueueStep[] {
  return steps.map((step, index) => ({
    ...step,
    onFinish: endsBlock(steps, index) ? stepFinish(step, entryOf(step, automatons), index === (steps.length - 1)) : 'none',
  }));
}

export function removeStep(steps: QueueStep[], index: number): QueueStep[] {
  return withBlockFinish(steps).filter((_step, position) => position !== index);
}

/** Moves the step at `from` to `to` (both in range); the other steps keep their order. */
export function moveStep(steps: QueueStep[], from: number, to: number): QueueStep[] {
  const moved = withBlockFinish(steps);
  moved.splice(to, 0, moved.splice(from, 1)[0]);
  return moved;
}
