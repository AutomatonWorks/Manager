/* One queued step as the Queue tab shows and edits it (Ultra's ui/steprow.js, the logic half): what its mode reads
   as, the modes it may change to, and whether it needs a stage picked. No DOM here. */

import type { AutomatonEntry } from './api';
import { LAUNCH_MENU_KEY, modeValue, stageTarget, type PickerGroup, type StageTarget } from './clients';
import type { QueueStep } from './dashboardState.svelte';

/** Why + Queue (and scheduling) refuses a macro: the automaton does not open the game for one. */
export const MACRO_ONLY_NOW = 'Macros need the game already open, so they can only be run now';
export const QUEUE_TITLE = 'Add this automaton+mode to a queue that runs back to back';

export function entryOf(step: QueueStep, automatons: AutomatonEntry[]): AutomatonEntry | undefined {
  return automatons.find((entry) => entry.id === step.automaton);
}

/** The mode as the automaton describes it, never as the key it travels as. */
export function stepMode(step: QueueStep, entry: AutomatonEntry | undefined): string {
  if (!step.mode) {
    return 'whatever it has configured';
  }
  return entry?.manifest?.launchModes.find((mode) => mode.key === step.mode)?.label ?? step.mode;
}

/** Launch modes only: macros are offered in the Run tab, which dispatches straight away. */
export function queueModeOptions(entry: AutomatonEntry | undefined): PickerGroup[] {
  const options = (entry?.manifest?.launchModes ?? [])
    .filter((mode) => mode.key !== LAUNCH_MENU_KEY)
    .map((mode) => ({ value: mode.key, label: mode.label, disabled: false }));
  return options.length > 0 ? [{ label: 'Launch modes', options }] : [];
}

/** The stage modal this step needs, or null when it needs none. */
export function stepStageTarget(step: QueueStep, entry: AutomatonEntry | undefined): StageTarget | null {
  return stageTarget(entry?.manifest, modeValue(step.mode));
}

/** A step pointed at another mode loses the stage picked for the old one. */
export function withMode(step: QueueStep, mode: string): QueueStep {
  return { automaton: step.automaton, mode, onFinish: step.onFinish };
}

/** Moves the step at `from` to `to` (both in range); the other steps keep their order. */
export function moveStep(steps: QueueStep[], from: number, to: number): QueueStep[] {
  const moved = [...steps];
  moved.splice(to, 0, moved.splice(from, 1)[0]);
  return moved;
}
