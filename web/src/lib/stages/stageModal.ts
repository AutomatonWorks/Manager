/* What the stage modal says and sends, worked out without the DOM (Ultra's zzz/state.js, coffee.js and
   preview.js): the amount field, the coffee row, the preview lines, the button label and the pick. */

import type { AmountFlow, CoffeeMode, Prefill, PreviewFlow, PreviewReply, StageTypeInfo } from './stageApi';

export type { CoffeeMode };

const BATTERY_MAX = 9999;
const RUNS_MIN = 1;
const RUNS_MAX = 9;
export const NOT_ENOUGH = 'Not enough battery for a run.';

export interface AmountSpec {
  label: 'Runs' | 'Battery';
  min: number;
  max: number;
}

export function amountSpec(type: StageTypeInfo | undefined): AmountSpec {
  if (type?.unit === 'runs') {
    return { label: 'Runs', min: RUNS_MIN, max: RUNS_MAX };
  }
  return { label: 'Battery', min: 0, max: BATTERY_MAX };
}

/** A typed amount as a whole number within what the field allows. */
export function clampAmount(spec: AmountSpec, value: unknown): number {
  const whole = Math.round(Number(value) || 0);
  return Math.min(spec.max, Math.max(spec.min, whole));
}

export type CoffeeView =
  /** today's coffee is already claimed (dailies done), so there is nothing to choose */
  | { claimed: true }
  /** locked: the type fixes the coffee (Area Patrol is always Special) */
  | { claimed: false; locked: boolean };

export interface CoffeeState {
  dailiesDone: boolean;
  /** the automaton offers its preset coffee as a setting the preset flow can write */
  presetChoice: boolean;
}

/** The coffee section (Ultra's zzz/coffee.js), or null when there is none: the combat flow ignores the coffee and
    Notorious Hunt has no bonus. The interactive choice is the bonus the macro claims; the preset one is the coffee
    the preset run drinks, for every type. */
export function coffeeView(flow: PreviewFlow, mode: CoffeeMode, state: CoffeeState): CoffeeView | null {
  if ((flow === 'combat') || ((flow === 'interactive') && (mode === 'hidden'))) {
    return null;
  }
  if (state.dailiesDone) {
    return { claimed: true };
  }
  if (flow === 'preset') {
    return state.presetChoice ? { claimed: false, locked: false } : null;
  }
  return { claimed: false, locked: mode === 'off' };
}

export interface PrefillNote {
  text: string;
  /** an hours-old reading would run the wrong amount, so it is a warning */
  stale: boolean;
}

/** The line under the amount (Ultra's renderPrefillNote); null where there is none. */
export function prefillNote(flow: PreviewFlow, type: StageTypeInfo | undefined, prefill: Prefill): PrefillNote | null {
  if ((flow === 'preset') || (type?.unit === 'runs')) {
    return null;
  }
  if (!prefill.available) {
    return { text: 'No HoYoLAB reading. Enter battery manually.', stale: false };
  }
  return prefill.stale === null ? null : { text: `HoYoLAB reading is stale (as of ${prefill.stale})`, stale: true };
}

export interface PreviewView {
  lines: { label: string; value: string; breakdown?: boolean }[];
  note: string;
  /** a preview CONFIRMED the battery does not pay for one run; unknown (not loaded yet) is never insufficient */
  insufficient: boolean;
}

export function costPerRun(runs: number[]): string {
  const counts = new Map<number, number>();
  for (const cost of runs) {
    counts.set(cost, (counts.get(cost) ?? 0) + 1);
  }
  return Array.from(counts, ([cost, count]) => count === 1 ? String(cost) : `${count} \u00d7 ${cost}`).join(' + ');
}

export function previewView(reply: PreviewReply | null): PreviewView {
  if (reply === null) {
    return { lines: [], note: '', insufficient: false };
  }
  if ('notoriousRuns' in reply) {
    return { lines: [{ label: 'Runs', value: String(reply.notoriousRuns) }], note: '', insufficient: false };
  }
  if (reply.batterySpent <= 0) {
    return { lines: [], note: NOT_ENOUGH, insufficient: true };
  }
  return {
    lines: [
      { label: 'Battery spent', value: String(reply.batterySpent) },
      { label: 'Runs', value: String(reply.runs.length) },
      { label: 'Battery per run', value: costPerRun(reply.runs), breakdown: true },
    ],
    note: '',
    insufficient: false,
  };
}

export function confirmLabel(insufficient: boolean): string {
  return insufficient ? 'Start combat anyway' : 'Start combat';
}

export interface PickState {
  typeId: number;
  stageId: number;
  amount: number;
  espresso: boolean;
}

/** The pick the macro run carries. The amount goes out as typed: a battery below one step is still sent. */
export function macroPick(state: PickState, flow: AmountFlow): Record<string, number> {
  return {
    typeId: state.typeId,
    stageId: state.stageId,
    amount: state.amount,
    espresso: (flow === 'interactive') && state.espresso ? 1 : 0,
  };
}

/** Where the picker starts: the saved stage when the catalog still has it, else the first type and stage. */
export function startingStage(
  types: { id: number; stages: { id: number }[] }[],
  saved: { type: number; stage: number } | null,
): { typeId: number; stageId: number | null } | null {
  const savedType = saved === null ? undefined : types.find((type) => type.id === saved.type);
  const type = savedType ?? types[0];
  if (type === undefined) {
    return null;
  }
  const savedStage = (saved !== null) && (savedType !== undefined) ? type.stages.find((stage) => stage.id === saved.stage) : undefined;
  return { typeId: type.id, stageId: (savedStage ?? type.stages[0])?.id ?? null };
}
