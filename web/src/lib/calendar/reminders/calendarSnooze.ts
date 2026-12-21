/* The snooze picker's stops and label, from Ultra's calendar/snooze.js: every server reset from the next one up to
   the latest the row may be snoozed to, plus that latest moment itself. */

import { calDelta, LOCALE } from '../rows/calendarRows';
import { nextServerReset } from '../calendarReset';

const DAY = 86400;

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
