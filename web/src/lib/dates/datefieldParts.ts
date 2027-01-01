/* Date field value model (Ultra's ui/datefield.js): the five segments D/M/Y/H/MI as nullable numbers, and the
   conversion to and from unix seconds. A null offset means the browser's local zone; a number is a fixed UTC offset
   in hours (the game's server time), applied without ever touching the browser zone. */

export type SegmentKey = 'd' | 'm' | 'y' | 'h' | 'mi';
export type DateParts = Record<SegmentKey, number | null>;
export interface CalendarDate { y: number; m: number; d: number }

export const SEGMENT_ORDER: readonly SegmentKey[] = ['d', 'm', 'y', 'h', 'mi'];

const SECONDS_PER_HOUR = 3600;
const MS_PER_SECOND = 1000;
const MONDAY_FIRST_SHIFT = 6;
const DAYS_PER_WEEK = 7;
const SHORT_MONTHS = [4, 6, 9, 11];

export function emptyParts(): DateParts {
  return { d: null, m: null, y: null, h: null, mi: null };
}

export function isComplete(parts: DateParts): boolean {
  return SEGMENT_ORDER.every((key) => parts[key] !== null);
}

export function daysInMonth(year: number, month: number): number {
  if (month === 2) {
    const leap = ((year % 4) === 0) && (((year % 100) !== 0) || ((year % 400) === 0));
    return leap ? 29 : 28;
  }
  return SHORT_MONTHS.includes(month) ? 30 : 31;
}

/** 0 = Monday ... 6 = Sunday, for a calendar date. */
export function weekdayMondayFirst(year: number, month: number, day: number): number {
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day);
  return (date.getUTCDay() + MONDAY_FIRST_SHIFT) % DAYS_PER_WEEK;
}

/** Unix seconds -> segments as a wall clock in the given offset; 0 (the "empty" value) -> all null. */
export function partsFromUnix(unix: number, offsetHours: number | null): DateParts {
  if (!unix) {
    return emptyParts();
  }
  if (offsetHours === null) {
    const local = new Date(unix * MS_PER_SECOND);
    return {
      d: local.getDate(), m: local.getMonth() + 1, y: local.getFullYear(),
      h: local.getHours(), mi: local.getMinutes(),
    };
  }
  const wall = new Date((unix + (offsetHours * SECONDS_PER_HOUR)) * MS_PER_SECOND);
  return {
    d: wall.getUTCDate(), m: wall.getUTCMonth() + 1, y: wall.getUTCFullYear(),
    h: wall.getUTCHours(), mi: wall.getUTCMinutes(),
  };
}

/** Segments -> unix seconds (seconds zeroed); 0 while any segment is still empty. */
export function unixFromParts(parts: DateParts, offsetHours: number | null): number {
  const { d, m, y, h, mi } = parts;
  if ((d === null) || (m === null) || (y === null) || (h === null) || (mi === null)) {
    return 0;
  }
  const date = new Date(0);
  if (offsetHours === null) {
    date.setFullYear(y, m - 1, d);
    date.setHours(h, mi, 0, 0);
    return Math.floor(date.getTime() / MS_PER_SECOND);
  }
  date.setUTCFullYear(y, m - 1, d);
  date.setUTCHours(h, mi, 0, 0);
  return Math.floor(date.getTime() / MS_PER_SECOND) - (offsetHours * SECONDS_PER_HOUR);
}

/** The wall clock "now" in the given offset: the month the Day field counts in until one is set. */
export function currentParts(offsetHours: number | null, nowMs: number = Date.now()): DateParts {
  return partsFromUnix(Math.floor(nowMs / MS_PER_SECOND), offsetHours);
}

/** The calendar date "today" in the given offset. */
export function currentDate(offsetHours: number | null, nowMs: number = Date.now()): CalendarDate {
  const { y, m, d } = currentParts(offsetHours, nowMs) as Record<SegmentKey, number>;
  return { y, m, d };
}

/** The month the Day field counts in: the set year and month, else today's. */
export function dayMonth(parts: DateParts, today: DateParts): { y: number; m: number } {
  return { y: parts.y ?? today.y ?? 1, m: parts.m ?? today.m ?? 1 };
}

/** A new month or year can leave the day past its end (31 -> February): pull it back in. */
export function fitDay(parts: DateParts, monthLength: number): void {
  if (parts.d !== null) {
    parts.d = Math.min(parts.d, monthLength);
  }
}

/** Moves a calendar date by whole days, across month and year ends. */
export function stepDate(date: CalendarDate, days: number): CalendarDate {
  const moved = new Date(0);
  moved.setUTCFullYear(date.y, date.m - 1, date.d + days);
  return { y: moved.getUTCFullYear(), m: moved.getUTCMonth() + 1, d: moved.getUTCDate() };
}

export function shiftMonth(view: { y: number; m: number }, delta: number): { y: number; m: number } {
  const index = ((view.y * 12) + (view.m - 1)) + delta;
  return { y: Math.floor(index / 12), m: (index % 12) + 1 };
}
