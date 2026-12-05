/* What a stored schedule says (Ultra's schedules.js, the logic half): the steps it dispatches, when it next comes
   round, its one-line summary, and the body that creates one. A schedule is a run dispatched at a time: the same step
   list the queue stores, handed to the same command when the clock comes round. No DOM here. */

import type { QueueStep } from './dashboardState.svelte';

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const EVERY_DAY = [0, 1, 2, 3, 4, 5, 6];
// a week and a day: today's time may have passed, and next week's same weekday is the furthest it can be
const LOOK_AHEAD_DAYS = 8;

export interface ScheduleData {
  queue?: QueueStep[];
  automaton?: string;
  mode?: string;
  onFinish?: string;
}

export interface Schedule {
  id: string;
  clientId: string;
  action: string;
  data: ScheduleData;
  /** "HH:MM", the manager's clock */
  at: string;
  /** 0 = Monday; empty = every day */
  days: number[];
  wake: boolean;
  enabled: boolean;
}

export interface ScheduleBody {
  clientId: string;
  action: 'run' | 'run_queue';
  data: ScheduleData;
  at: string;
  days: number[];
  wake: boolean;
}

/** The steps a schedule will dispatch: one, or a whole staged queue. */
export function stepsOf(schedule: Schedule): ScheduleData[] {
  if (schedule.data.queue) {
    return schedule.data.queue;
  }
  return schedule.data.automaton ? [schedule.data] : [];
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
    if ((!schedule.enabled) || !stepsOf(schedule).some((step) => step.automaton === automaton)) {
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
  const steps = stepsOf(schedule).length;
  let what = `run ${schedule.data.automaton ?? ''}`.trim();
  if (schedule.action === 'run_queue') {
    what = `run ${steps} step${steps === 1 ? '' : 's'}`;
  } else if (schedule.action === 'close_game') {
    what = 'close the game';
  } else if (schedule.action === 'stop') {
    what = 'stop the run';
  }
  return `${when} - ${what}${schedule.wake ? ' - wake first' : ''}`;
}

/** One step goes as a run, several as a queue. A step with a preset stage goes as a queue too: only a queue step
    carries one. */
export function scheduleBody(clientId: string, steps: QueueStep[], at: string, days: Set<number>, wake: boolean): ScheduleBody {
  const asQueue = (steps.length > 1) || (steps[0]?.preset !== undefined);
  return {
    clientId,
    action: asQueue ? 'run_queue' : 'run',
    data: asQueue ? { queue: steps } : { automaton: steps[0].automaton, mode: steps[0].mode, onFinish: steps[0].onFinish },
    at,
    days: [...days].sort((left, right) => left - right),
    wake,
  };
}
