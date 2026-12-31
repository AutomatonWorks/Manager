/* Settings > Alert thresholds (server/routes/AlertThresholds.py): the effective table, in stored units (hours,
   percent), with snake_case field names as the server keeps them. */

import { request } from '../api';
import type { GameKey } from '../calendar/calendarTypes';
import { durationError, parseDuration } from '../calendar/editing/thresholdDuration';

export type ThresholdLine = Record<string, number | boolean>;
export type ThresholdTable = Partial<Record<GameKey, Record<string, ThresholdLine>>>;

export interface ThresholdData {
  /** the games the tab shows, in dashboard order */
  games: GameKey[];
  thresholds: ThresholdTable;
  fields: Partial<Record<GameKey, { line: string; label: string }[]>>;
}

export const MAX_LEAD_HOURS = 720;

/** [field, colour class, label, unit, min, max, step], in display order. */
export const FIELD_SHAPES = [
  ['amber_h', 'amber', 'Warning', 'h', 1, 168, 0.5],
  ['red_h', 'red', 'Urgent', 'h', 1, 168, 0.5],
  ['warn_pct', 'amber', 'Warning', '%', 0, 100, 1],
  ['urgent_pct', 'red', 'Urgent', '%', 0, 100, 1],
] as const;

const RANGES = [
  ...FIELD_SHAPES.map(([key, , , , min, max]) => [key, min, max] as const),
  ['lead_h', 1, MAX_LEAD_HOURS] as const,
];

/** Only explicit edits apply across games. Empty fields keep each game's original value. */
export interface SharedEdits {
  leadText?: string;
  events: Record<string, number>;
  banner: Record<string, number>;
}

export function commonValue(data: ThresholdData, line: string, field: string): number | null {
  const values = data.games.map((game) => data.thresholds[game]?.[line]?.[field]);
  const first = values[0];
  return ((typeof first === 'number') && values.every((value) => value === first)) ? first : null;
}

export function leadProblem(text = ''): string {
  const problem = durationError(text, '', MAX_LEAD_HOURS);
  const hours = parseDuration(text);
  return ((hours !== null) && (hours < 1)) ? 'Enter at least 1h.' : problem;
}

export function editedThresholds(data: ThresholdData, edits: SharedEdits): ThresholdTable {
  const table = structuredClone(data.thresholds);
  const lead = parseDuration(edits.leadText ?? '');
  for (const game of data.games) {
    const lines = table[game];
    if (lines?.events) {
      Object.assign(lines.events, edits.events);
      if (lead !== null) {
        lines.events.lead_h = lead;
      }
    }
    if (lines?.banner) {
      Object.assign(lines.banner, edits.banner);
    }
  }
  clampFields(table);
  return table;
}

/** A value clamped to the field's range and rounded to one decimal. */
export function clampedField(value: number, min: number, max: number): number {
  return Math.round(Math.min(max, Math.max(min, value)) * 10) / 10;
}

/** Clamp the copy sent by Save, leaving the draft as typed. */
function clampFields(table: ThresholdTable): void {
  for (const lines of Object.values(table)) {
    for (const values of Object.values(lines)) {
      for (const [field, min, max] of RANGES) {
        const value = values[field];
        if (typeof value === 'number') {
          values[field] = clampedField(value, min, max);
        }
      }
    }
  }
}

export function fetchThresholds(): Promise<ThresholdData> {
  return request<ThresholdData>('/api/thresholds');
}

export function saveThresholds(thresholds: ThresholdTable): Promise<ThresholdData> {
  return request<ThresholdData>('/api/thresholds', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ thresholds }),
  });
}
