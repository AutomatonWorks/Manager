/* What a stored schedule says (Ultra's schedules.js, the logic half): when it next comes
   round, its one-line summary, and the body that creates one. A schedule is a run dispatched at a time: the same step
   list the queue stores, handed to the same command when the clock comes round. No DOM here. */

import type { QueueStep } from '../dashboard/dashboardState.svelte';

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const EVERY_DAY = [0, 1, 2, 3, 4, 5, 6];
// a week and a day: today's time may have passed, and next week's same weekday is the furthest it can be
const LOOK_AHEAD_DAYS = 8;

export interface Schedule {
  id: string;
  clientId: string;
  /** what it runs: the same step list the queue stores */
  steps: QueueStep[];
  /** "HH:MM", the manager's clock */
  at: string;
  /** 0 = Monday; empty = every day */
  days: number[];
  wake: boolean;
  enabled: boolean;
}

export interface ScheduleBody {
  clientId: string;
  steps: QueueStep[];
  at: string;
  days: number[];
  wake: boolean;
}

/** When it next comes round after `now`. Days are Mon=0 (the scheduler's own numbering), which is not JS's Sun=0. */
export function nextOccurrence(schedule: Schedule, now: Date): Date | null {
  const hhmm = /^(\d{2}):(\d{2})$/.exec(schedule.at || '');
  if (hhmm === null) {
    return null;
  }
  const days = schedule.days.length > 0 ? schedule.days : EVERY_DAY;
  for (let offset = 0; offset < LOOK_AHEAD_DAYS; offset++) {
    const when = new Date(now);
    when.setDate(now.getDate() + offset);
    when.setHours(Number(hhmm[1]), Number(hhmm[2]), 0, 0);
    if ((when > now) && days.includes((when.getDay() + 6) % 7)) {
      return when;
    }
  }
  return null;
}

/** The soonest moment one of these enabled schedules runs that automaton, or null. */
export function nextRunFor(schedules: Schedule[], automaton: string, now: Date = new Date()): Date | null {
  let soonest: Date | null = null;
  for (const schedule of schedules) {
    if ((!schedule.enabled) || !schedule.steps.some((step) => step.automaton === automaton)) {
      continue;
    }
    const when = nextOccurrence(schedule, now);
    if ((when !== null) && ((soonest === null) || (when < soonest))) {
      soonest = when;
    }
  }
  return soonest;
}

export function scheduleSummary(schedule: Schedule): string {
  const when = schedule.days.length > 0 ? schedule.days.map((day) => DAYS[day]).join(' ') : 'every day';
  const count = schedule.steps.length;
  const name = schedule.steps[0]?.accountName;
  const what = count === 1 ? `run ${schedule.steps[0].automaton}${name ? ' (' + name + ')' : ''}` : `run ${count} steps`;
  return `${when} - ${what}${schedule.wake ? ' - wake first' : ''}`;
}

export function scheduleBody(clientId: string, steps: QueueStep[], at: string, days: Set<number>, wake: boolean): ScheduleBody {
  return { clientId, steps, at, days: [...days].sort((left, right) => left - right), wake };
}
