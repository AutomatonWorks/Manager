/* What each date field segment accepts and what its popup grid offers (Ultra's FIELD_CONFIGS in datefield.js). */

import { weekdayMondayFirst, type CalendarDate, type SegmentKey } from './datefieldParts';

export interface SegmentConfig {
  min: number;
  max: number;
  /** spacing of the popup grid cells; the arrows and the keyboard always step by 1 */
  step: number;
  digits: number;
  /** columns of the popup grid */
  cols: number;
}

export const SEGMENT_CONFIG: Record<SegmentKey, SegmentConfig> = {
  d: { min: 1, max: 31, step: 1, digits: 2, cols: 7 },
  m: { min: 1, max: 12, step: 1, digits: 2, cols: 3 },
  y: { min: 1, max: 9999, step: 1, digits: 4, cols: 1 },
  h: { min: 0, max: 23, step: 1, digits: 2, cols: 6 },
  // every 5th minute: 60 flat cells is unwieldy
  mi: { min: 0, max: 59, step: 5, digits: 2, cols: 4 },
};

export const SEGMENT_NAMES: Record<SegmentKey, string> = {
  d: 'Day', m: 'Month', y: 'Year', h: 'Hour', mi: 'Minute',
};

export const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];
export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/** Every grid runs small to large, so up/left go back one and down/right forward, like its arrows. */
export const ARROW_STEPS: Record<string, number> = { ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1 };

/** The calendar popup's keys, in days: across a week row, or down a weekday column. */
export const CALENDAR_STEPS: Record<string, number> = { ArrowUp: -7, ArrowLeft: -1, ArrowDown: 7, ArrowRight: 1 };

const YEAR_WINDOW = 1; // the year grid: the set year and one either side
const TOUCH_YEARS_BEFORE = 1;
const TOUCH_YEARS_AFTER = 5;
const MONTH_ABBREVIATION = 3;

export function formatSegment(key: SegmentKey, value: number): string {
  return String(value).padStart(SEGMENT_CONFIG[key].digits, '0');
}

/** The label of a popup grid cell: months are named there, the field itself stays a number. */
export function cellLabel(key: SegmentKey, value: number): string {
  return (key === 'm') ? MONTH_NAMES[value - 1].slice(0, MONTH_ABBREVIATION) : formatSegment(key, value);
}

/** "Tue 12 Jan" */
export function shortDate({ y, m, d }: CalendarDate): string {
  return `${WEEKDAYS[weekdayMondayFirst(y, m, d)]} ${d} ${cellLabel('m', m)}`;
}

export function clampSegment(key: SegmentKey, value: number, monthLength: number): number {
  const config = SEGMENT_CONFIG[key];
  const max = (key === 'd') ? monthLength : config.max;
  return Math.min(max, Math.max(config.min, value));
}

/** Digits only, cut to the segment's width: what typing into the field leaves behind. */
export function sanitizeTyped(text: string, digits: number): string {
  return text.replace(/\D/g, '').slice(0, digits);
}

function range(from: number, to: number, step: number): number[] {
  const out: number[] = [];
  for (let n = from; n <= to; n += step) {
    out.push(n);
  }
  return out;
}

/** The popup grid's cells; the year grid is a window around `year` (no finite range exists for it). */
export function gridValues(key: SegmentKey, monthLength: number, year: number): number[] {
  const config = SEGMENT_CONFIG[key];
  if (key === 'y') {
    return range(year - YEAR_WINDOW, year + YEAR_WINDOW, 1).filter((n) => (n >= config.min) && (n <= config.max));
  }
  return range(config.min, (key === 'd') ? monthLength : config.max, config.step);
}

/** The touch <select>'s options: a practical span for the year, and the current value always present. */
export function selectValues(
  key: SegmentKey, monthLength: number, thisYear: number, current: number | null,
): number[] {
  const values = (key === 'y')
    ? range(thisYear - TOUCH_YEARS_BEFORE, thisYear + TOUCH_YEARS_AFTER, 1)
    : gridValues(key, monthLength, thisYear);
  if ((current !== null) && !values.includes(current)) {
    values.push(current);
    values.sort((a, b) => a - b);
  }
  return values;
}

/** Blank cells that put the 1st of the month under its own (Monday-first) weekday. */
export function monthLeadBlanks(year: number, month: number): number {
  return weekdayMondayFirst(year, month, 1);
}
