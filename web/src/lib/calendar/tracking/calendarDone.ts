/* What marking a row done or not done sends (POST /api/calendar/done). */

import type { CalendarRow, DoneBody } from '../calendarTypes';

const WEEK_DAYS = 7;

/** Done is the row's account's own. Marking a recurring item done completes only this occurrence (its startTime is the projected one, not the
    anchor). Ticking a repeatable item capped below 7 days a week spends one of that week's days and un-ticking
    gives it back; a count left from an earlier week counts as zero, as the server reads it. */
export function doneBody(row: CalendarRow, done: boolean, weekStart: number): DoneBody {
  const body: DoneBody = { key: row.fileKey, account: row.account, done, occurrence: done ? row.startTime : null };
  const cap = row.daysPerWeek || 0;
  if ((cap <= 0) || (cap >= WEEK_DAYS)) {
    return body;
  }
  const count = row.doneWeek === weekStart ? (row.doneCount || 0) : 0;
  return { ...body, doneWeek: weekStart, doneCount: done ? (count + 1) : Math.max(0, count - 1) };
}
