/* Settings > Alert thresholds (server/routes/AlertThresholds.py): the effective table, in stored units (hours,
   percent), with snake_case field names as the server keeps them. */

import { request } from '../api';
import type { GameKey } from '../calendar/calendarTypes';

export type ThresholdLine = Record<string, number | boolean>;
export type ThresholdTable = Partial<Record<GameKey, Record<string, ThresholdLine>>>;

export interface ThresholdData {
  /** the games the tab shows, in dashboard order */
  games: GameKey[];
  thresholds: ThresholdTable;
  fields: Partial<Record<GameKey, { line: string; label: string }[]>>;
}

/** [field, colour class, label, unit, min, max, step]: one control per numeric field a line has, in this order. */
export const FIELD_SHAPES: [string, string, string, string, number, number, number][] = [
  ['red_h', 'red', 'Urgent', 'h', 1, 168, 0.5],
  ['amber_h', 'amber', 'Warn', 'h', 1, 168, 0.5],
  ['urgent_pct', 'red', 'Urgent', '%', 0, 100, 1],
  ['warn_pct', 'amber', 'Warn', '%', 0, 100, 1],
  // not a traffic-light stage: how far before an item's start it moves from Upcoming onto the card
  ['lead_h', '', 'Lead time', 'h', 1, 720, 1],
];

/** What a line's Urgent / Warn count: hours left, or the share of an item's time left (the events line). */
export function thresholdUnitNote(values: Record<string, unknown>): string {
  return ('urgent_pct' in values) ? '% of time remaining' : 'hours remaining';
}

/** A value clamped to the field's range and rounded to one decimal. */
export function clampedField(value: number, min: number, max: number): number {
  return Math.round(Math.min(max, Math.max(min, value)) * 10) / 10;
}

/** The table with every numeric field clamped to its range, as Save sends it. */
export function clampedTable(table: ThresholdTable): ThresholdTable {
  const result: ThresholdTable = structuredClone(table);
  for (const lines of Object.values(result)) {
    for (const values of Object.values(lines)) {
      for (const [field, , , , min, max] of FIELD_SHAPES) {
        const value = values[field];
        if (typeof value === 'number') {
          values[field] = clampedField(value, min, max);
        }
      }
    }
  }
  return result;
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
