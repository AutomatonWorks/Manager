/* The item modal's Notify tab: the reminder's delay as typed, what Save does with it and when it fires. An untouched
   delay is never sent, so the stored moment stays exact although the field shows it rounded. */

import type { CalendarRow } from '../calendarTypes';
import { LOCALE } from '../rows/calendarRows';
import type { ItemForm } from './calendarItemForm';
import { durationError, durationText, parseDuration } from './thresholdDuration';

const HOUR = 3600;
const DAY_HOURS = 24;
export const MAX_NOTIFY_HOURS = 3650 * DAY_HOURS;

export type NotifyPlan =
  | { kind: 'none' }
  | { kind: 'scheduled'; at: number }
  | { kind: 'changed'; at: number }
  | { kind: 'clearing' };

/** The time left to a reminder, rounded up to whole hours. */
export function notifyText(remindAt: number | null, now: number): string {
  if (remindAt === null) {
    return '';
  }
  return durationText(Math.max(1, Math.ceil((remindAt - now) / HOUR)));
}

/** What stops the delay from saving, "" when nothing does. */
export function notifyError(form: ItemForm, initial: ItemForm): string {
  return durationError(form.notifyText, initial.notifyText, MAX_NOTIFY_HOURS);
}

/** The hours in the field, 0 while it is blank or no duration. */
export function notifyHours(form: ItemForm): number {
  return parseDuration(form.notifyText) ?? 0;
}

/** The delay as Save sends it: undefined when untouched, null to clear, or days from now. */
export function notifyDays(form: ItemForm, initial: ItemForm): number | null | undefined {
  if (form.notifyText === initial.notifyText) {
    return undefined;
  }
  const hours = notifyHours(form);
  return (hours === 0) ? null : (hours / DAY_HOURS);
}

/** What Save would leave. A refused delay changes nothing, so the stored reminder still stands. */
export function notifyPlan(form: ItemForm, initial: ItemForm, item: CalendarRow | null, now: number): NotifyPlan {
  const remindAt = item?.remindAt ?? null;
  const days = notifyDays(form, initial);
  if ((days === undefined) || (notifyError(form, initial) !== '')) {
    return (remindAt === null) ? { kind: 'none' } : { kind: 'scheduled', at: remindAt };
  }
  if (days === null) {
    return (remindAt === null) ? { kind: 'none' } : { kind: 'clearing' };
  }
  return { kind: 'changed', at: now + (notifyHours(form) * HOUR) };
}

/** "Wed 30 Dec, 19:00" in the reader's timezone, with the year when it is not this one. */
export function notifyDate(at: number, now: number): string {
  const date = new Date(at * 1000);
  const thisYear = date.getFullYear() === new Date(now * 1000).getFullYear();
  const weekday = date.toLocaleDateString(LOCALE, { weekday: 'short' });
  const day = date.toLocaleDateString(LOCALE, { day: 'numeric', month: 'short', year: thisYear ? undefined : 'numeric' });
  const time = date.toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' });
  return `${weekday} ${day}, ${time}`;
}
