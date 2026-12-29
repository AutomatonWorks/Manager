/* Showing done and snooze at once: what the row will say, written on the payload before the server has answered. The
   reload after the answer brings the server's own version. */

import type { CalendarPayload, CalendarRow } from '../calendarTypes';

export type RowChange = Partial<Pick<CalendarRow, 'done' | 'level' | 'snoozed' | 'snoozedUntil' | 'soon'>>;

export function doneChange(done: boolean): RowChange {
  return done ? { done, level: 'done' } : { done };
}

/** A snoozed row leaves the card for Upcoming; whether an unsnoozed one is soon again is the server's to say. */
export function snoozeChange(until: number | null): RowChange {
  return (until === null) ? { snoozed: false, snoozedUntil: null } : { snoozed: true, snoozedUntil: until, soon: false };
}

/** Writes `change` on that account's row and returns what it replaced; null when the payload no longer has the row. */
export function patchRow(payload: CalendarPayload | null, row: CalendarRow, change: RowChange): RowChange | null {
  const found = payload?.items[row.game]?.find((entry) => (entry.key === row.key) && (entry.account === row.account));
  if (found === undefined) {
    return null;
  }
  const { done, level, snoozed, snoozedUntil, soon } = found;
  Object.assign(found, change);
  return { done, level, snoozed, snoozedUntil, soon };
}
