/* The snooze picker's stops and labels, from Ultra's calendar/snooze.js: every server reset from the next one up to
   the latest the row may be snoozed to, plus that latest moment itself. */

import { calDelta, LOCALE } from '../rows/calendarRows';
import { nextServerReset } from '../calendarReset';
import { durationText } from '../editing/thresholdDuration';

const DAY = 86400;
const HOUR = 3600;
const DAY_HOURS = 24;
const WEEK_HOURS = 7 * DAY_HOURS;

export function snoozeStops(snoozeMax: number, offsetHours: number, now: number): number[] {
  const stops: number[] = [];
  for (let stop = nextServerReset(offsetHours, now); stop < snoozeMax; stop += DAY) {
    stops.push(stop);
  }
  stops.push(snoozeMax);
  return stops;
}

/** "1d 3h mon": how long from now, and which day it lands on. */
export function snoozeLabel(until: number, now: number): string {
  const day = new Date(until * 1000).toLocaleDateString(LOCALE, { weekday: 'short' }).toLowerCase();
  return `${calDelta(until - now)} ${day}`;
}

/** "Sun, 3 Jan" and "05:00" in the reader's own timezone. */
export function snoozeTarget(until: number): { day: string; time: string } {
  const date = new Date(until * 1000);
  const weekday = date.toLocaleDateString(LOCALE, { weekday: 'short' });
  const day = date.toLocaleDateString(LOCALE, { day: 'numeric', month: 'short' });
  const time = date.toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' });
  return { day: `${weekday}, ${day}`, time };
}

/** "in 1d 9h", rounded up: whole hours below a week, whole days from a week on. */
export function snoozeRemaining(until: number, now: number): string {
  const hours = Math.max(1, Math.ceil((until - now) / HOUR));
  const shown = (hours >= WEEK_HOURS) ? (Math.ceil(hours / DAY_HOURS) * DAY_HOURS) : hours;
  return `in ${durationText(shown)}`;
}
