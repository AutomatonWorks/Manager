/* What the item modal's Alert thresholds tab shows: the hours each threshold takes effect at, typed or inherited from
   the game, by the server's rules (eventcalendar/items/Levels.py). */

import type { CalendarRow, EventThresholds } from '../calendarTypes';
import { thresholdHours, type ItemForm } from './calendarItemForm';

const HOUR = 3600;
const DAY_HOURS = 24;
const WEEK_HOURS = 7 * DAY_HOURS;
// an end is often the last second or minute of its window (03:59:59, 03:59), which still counts as the whole hour
const INCLUSIVE_END_SECONDS = 60;
// drops binary noise (0.07 * 100 is 7.000000000000001), which rounding up would turn into a whole extra hour
const NOISE_DECIMALS = 6;

export interface EffectiveThresholds {
  redH: number;
  amberH: number;
  leadH: number;
}

/** The hours of the window the percentages count on. An item that resets daily runs one game day at a time. */
function windowHours(form: ItemForm, now: number): number {
  if (form.repeatable && (now <= form.end)) {
    return DAY_HOURS;
  }
  const seconds = Math.max(1, form.end - form.start);
  const whole = Math.ceil(seconds / HOUR);
  return (((whole * HOUR) - seconds) <= INCLUSIVE_END_SECONDS) ? whole : (seconds / HOUR);
}

function percentHours(percent: number, hours: number): number {
  const exact = Number(((percent * hours) / 100).toFixed(NOISE_DECIMALS));
  const step = (hours >= WEEK_HOURS) ? DAY_HOURS : 1;
  return Math.ceil(exact / step) * step;
}

/** What blank fields take from the game: Warning and Urgent rounded up, to whole days from a week on and to whole
    hours below that. */
export function inheritedThresholds(form: ItemForm, defaults: EventThresholds, now: number): EffectiveThresholds {
  const hours = windowHours(form, now);
  return {
    redH: percentHours(defaults.urgentPct, hours),
    amberH: percentHours(defaults.warnPct, hours),
    leadH: defaults.leadH,
  };
}

/** The exact hours Save would leave in effect. initial is the form as it opened. */
export function effectiveThresholds(form: ItemForm, initial: ItemForm, item: CalendarRow | null, inherited: EffectiveThresholds): EffectiveThresholds {
  return {
    redH: thresholdHours(form.redText, initial.redText, item?.redH ?? null) ?? inherited.redH,
    amberH: thresholdHours(form.amberText, initial.amberText, item?.amberH ?? null) ?? inherited.amberH,
    leadH: thresholdHours(form.leadText, initial.leadText, item?.leadH ?? null) ?? inherited.leadH,
  };
}

/** The urgent level wins from the moment it starts, so a warning that starts no earlier never shows. */
export function isWarningSkipped(effective: EffectiveThresholds): boolean {
  return effective.redH >= effective.amberH;
}

export function hasOverrides(form: ItemForm): boolean {
  return [form.redText, form.amberText, form.leadText].some((text) => text.trim() !== '');
}
