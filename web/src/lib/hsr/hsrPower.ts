/* The HSR preset picker's Trailblaze Power (server/routes/Hsr.py): what HoYoLAB last read and what a preset run of
   the picked stage type spends, shown the way HSR's own picker lists it. */

import { request } from '../api';
import type { AutomatonEntry } from '../api';
import type { SettingValues } from '../settings/settingsSchema';

const HSR_APP = 'HSR-Automaton';
const ATTEMPTS_KEY = 'max_attempts_per_run';
const ATTEMPTS_CAP = 24;
export const NOT_ENOUGH_POWER = 'Not enough Trailblaze Power for a run.';

export type HsrPrefill =
  | { available: false }
  | { available: true; powerCurrent: number; powerMax: number; echoLeft: number; stale: string | null };

export type HsrPreview = { unavailable: string } | { powerSpent: number; attempts: number; runs: number[] };

export interface HsrPreviewView {
  lines: { label: string; value: string }[];
  /** "Weekly Limit Reached" or "not enough", else '' */
  note: string;
  /** the type cannot run at all this week: Run is greyed out */
  blocked: boolean;
}

export function isHsr(entry: AutomatonEntry | undefined): boolean {
  return entry?.manifest?.app === HSR_APP;
}

/** The account's max attempts per run, or the cap when it has none. */
export function savedAttempts(values: SettingValues): number {
  const value = values[ATTEMPTS_KEY];
  return (typeof value === 'number') && (value >= 1) && (value <= ATTEMPTS_CAP) ? value : ATTEMPTS_CAP;
}

export async function fetchHsrPrefill(): Promise<HsrPrefill> {
  try {
    return await request<HsrPrefill>('/api/hsr/prefill');
  } catch {
    return { available: false };
  }
}

export function fetchHsrPreview(typeId: number, prefill: HsrPrefill & { available: true }, attemptsPerRun: number): Promise<HsrPreview> {
  return request<HsrPreview>('/api/hsr/preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ typeId, amount: prefill.powerCurrent, attemptsPerRun, echoLeft: prefill.echoLeft }),
  });
}

export function hsrPreviewView(reply: HsrPreview | null): HsrPreviewView {
  if (reply === null) {
    return { lines: [], note: '', blocked: false };
  }
  if ('unavailable' in reply) {
    return { lines: [], note: reply.unavailable, blocked: true };
  }
  if (reply.powerSpent <= 0) {
    return { lines: [], note: NOT_ENOUGH_POWER, blocked: false };
  }
  return {
    lines: [
      { label: 'Trailblaze Power', value: String(reply.powerSpent) },
      { label: 'Attempts', value: String(reply.attempts) },
      { label: 'Runs', value: `${reply.runs.length} (${reply.runs.join(', ')})` },
    ],
    note: '',
    blocked: false,
  };
}
