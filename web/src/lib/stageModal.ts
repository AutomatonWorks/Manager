/* What the stage modal says and sends, worked out without the DOM (Ultra's zzz/state.js, coffee.js and
   preview.js): the amount field, the coffee row, the preview lines, the button label and the pick. */

import type { AmountFlow, CoffeeMode, PreviewReply, StageTypeInfo } from './stageApi';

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

export interface CoffeeView {
  /** the type fixes the coffee (Area Patrol is always Special) */
  locked: boolean;
  label: string;
}

/** The coffee row, or null when there is none: the combat flow ignores it and Notorious Hunt has no bonus. */
export function coffeeView(flow: AmountFlow | 'preset', mode: CoffeeMode, espresso: boolean): CoffeeView | null {
  if ((flow !== 'interactive') || (mode === 'hidden')) {
    return null;
  }
  if (mode === 'off') {
    return { locked: true, label: 'Special only' };
  }
  return { locked: false, label: espresso ? 'Espresso (+60)' : 'Special (+80)' };
}

export interface PreviewView {
  lines: { label: string; value: string }[];
  note: string;
  /** a preview CONFIRMED the battery does not pay for one run; unknown (not loaded yet) is never insufficient */
  insufficient: boolean;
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
      { label: 'Runs', value: `${reply.runs.length} (${reply.runs.join(', ')})` },
    ],
    note: '',
    insufficient: false,
  };
}

export function confirmLabel(insufficient: boolean): string {
  return insufficient ? 'Start Combat Anyway' : 'Start Combat';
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
  types: StageTypeInfo[],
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
