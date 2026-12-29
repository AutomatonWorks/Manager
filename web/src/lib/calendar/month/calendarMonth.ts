/* The month view's content, from Ultra's calendar/month.js: every occurrence that touches a month (the rows
   themselves, recurring items projected cycle by cycle, challenges projected from their known cadence, and the
   banner windows), then one chip per item per day. Days are the browser's own; a recurring item's projection is
   done in its game's server time, like the server's own. Times here are milliseconds.
   An item shows once per day whatever the number of accounts its rows come for; its chip is done only when every
   account in the payload has it done for that window. */

import { RESET_HOUR } from '../calendarReset';
import type { CalendarPayload, CalendarRow, GameKey } from '../calendarTypes';

export type ChipKind = 'ev' | 'rm' | 'ch' | 'bn' | 'no';

/** what a chip can look like; each has its own colour, so filtering by a kind matches what the eye picks out */
export const KINDS: readonly [ChipKind, string][] = [
  ['ev', 'Event'],
  ['rm', 'Reminder'],
  ['ch', 'Challenge'],
  ['bn', 'Banner'],
  ['no', 'Notice'],
];

interface Cadence {
  monthlyDay?: number;
  everyDays?: number;
}

// Known refresh cadences, by challenge name, for projecting future cycles into the grid. HSR's are unknown
// until watched (#5), so HSR gets no projection.
const CHALLENGE_CADENCE: Partial<Record<GameKey, Record<string, Cadence>>> = {
  genshin: { 'Imaginarium Theater': { monthlyDay: 1 }, 'Spiral Abyss': { monthlyDay: 16 } },
  zzz: { 'Shiyu Defense': { everyDays: 28 }, 'Deadly Assault': { everyDays: 28 } },
};

const DAY_MS = 86_400_000;
const HOUR_MS = 3_600_000;
const CADENCE_CYCLES = 26;
const RECURRING_GUARD = 500;
// a projected monthly cycle this close to the real one is the real one
const SAME_CYCLE_MS = 3 * DAY_MS;

export interface Occurrence {
  game: GameKey;
  name: string;
  kind: ChipKind;
  start: number;
  end: number;
  projected: boolean;
  identity: string;
  /** the calendar row it comes from (one account's); null for a banner window */
  row: CalendarRow | null;
  /** the row's own window, done for every account the payload has a row of it for */
  done: boolean;
}

export function kindOf(category: string): ChipKind {
  const kinds: Record<string, ChipKind> = { challenge: 'ch', banner: 'bn', notice: 'no', reminder: 'rm' };
  return kinds[category] ?? 'ev';
}

type Push = (start: number, end: number, projected: boolean) => void;

interface Window {
  start: number;
  end: number;
}

function monthlyOccurrences(push: Push, row: CalendarRow, month: Window, offsetMs: number): void {
  const anchorStart = row.baseStart * 1000;
  const duration = (row.baseEnd - row.baseStart) * 1000;
  const first = new Date(month.start);
  const anchorServer = new Date(anchorStart + offsetMs);
  for (let shift = -1; shift <= 1; shift++) {
    const daysInTarget = new Date(Date.UTC(first.getFullYear(), first.getMonth() + shift + 1, 0)).getUTCDate();
    const day = Math.min(row.repeatMonthlyDay, daysInTarget);
    const start = Date.UTC(first.getFullYear(), first.getMonth() + shift, day,
      anchorServer.getUTCHours(), anchorServer.getUTCMinutes()) - offsetMs;
    if (start >= anchorStart) {
      push(start, start + duration, false);
    }
  }
}

function everyDaysOccurrences(push: Push, row: CalendarRow, month: Window): void {
  const anchorStart = row.baseStart * 1000;
  const duration = (row.baseEnd - row.baseStart) * 1000;
  const cycle = row.repeatDays * DAY_MS;
  let index = Math.max(0, Math.floor((month.start - anchorStart) / cycle) - 1);
  for (let guard = 0; guard < RECURRING_GUARD; guard++, index++) {
    const start = anchorStart + (index * cycle);
    if (start >= month.end) {
      break;
    }
    push(start, start + duration, false);
  }
}

/** Projected cycles of a challenge whose row only carries the current one. */
function cadenceOccurrences(push: Push, game: GameKey, row: CalendarRow, month: Window, offsetMs: number): void {
  const cadence = CHALLENGE_CADENCE[game]?.[row.name];
  const start = row.startTime * 1000;
  const end = row.endTime * 1000;
  if (cadence?.monthlyDay !== undefined) {
    // this month's and last month's cycles (each runs to the same day of the next month), minus the real one
    const first = new Date(month.start);
    for (const shift of [-1, 0]) {
      const cycleStart = Date.UTC(first.getFullYear(), first.getMonth() + shift, cadence.monthlyDay, RESET_HOUR) - offsetMs;
      const cycleEnd = Date.UTC(first.getFullYear(), first.getMonth() + shift + 1, cadence.monthlyDay, RESET_HOUR) - offsetMs;
      if ((Math.abs(cycleStart - start) >= SAME_CYCLE_MS) && (cycleStart >= start)) {
        push(cycleStart, cycleEnd, true);
      }
    }
  } else if (cadence?.everyDays !== undefined) {
    for (let cycle = 1; cycle <= CADENCE_CYCLES; cycle++) {
      const cycleStart = start + (cycle * cadence.everyDays * DAY_MS);
      push(cycleStart, cycleStart + (end - start), true);
    }
  }
}

function gameOffsetsMs(payload: CalendarPayload): Partial<Record<GameKey, number>> {
  return Object.fromEntries(payload.games.map((game) => [game.key, game.resetUtcOffsetHours * HOUR_MS]));
}

function rowOccurrences(push: (row: CalendarRow, identity: string) => Push, game: GameKey, rows: CalendarRow[],
  month: Window, offsetMs: number): void {
  // a recurring item done for its current cycle arrives as two rows (that cycle and a preview of the next) with
  // one anchor: project the month from the first and skip the other, or every cycle would double up
  const projected = new Set<string>();
  for (const row of rows) {
    if ((row.repeatDays > 0) || (row.repeatMonthlyDay > 0)) {
      if (projected.has(row.fileKey)) {
        continue;
      }
      projected.add(row.fileKey);
      const into = push(row, `${game}:${row.fileKey}`);
      if (row.repeatMonthlyDay > 0) {
        monthlyOccurrences(into, row, month, offsetMs);
      } else {
        everyDaysOccurrences(into, row, month);
      }
      continue;
    }
    // a source gives each cycle its own key, so its cycles meet by name; the user's items are each their own
    const into = push(row, `${game}:${row.origin === 'user' ? row.fileKey : row.name}`);
    into(row.startTime * 1000, row.endTime * 1000, false);
    cadenceOccurrences(into, game, row, month, offsetMs);
  }
}

/** Every account's rows by row key: the same occurrence of one item, once per account. */
function rowsByKey(rows: CalendarRow[]): Map<string, CalendarRow[]> {
  const byKey = new Map<string, CalendarRow[]>();
  for (const row of rows) {
    byKey.set(row.key, [...(byKey.get(row.key) ?? []), row]);
  }
  return byKey;
}

function doneByAll(row: CalendarRow | null, siblings: CalendarRow[], start: number, projected: boolean): boolean {
  return (row !== null) && !projected && (start === (row.startTime * 1000)) && siblings.every((each) => each.done);
}

/** Every occurrence touching [monthStart, monthEnd). */
export function monthOccurrences(payload: CalendarPayload, monthStart: Date, monthEnd: Date): Occurrence[] {
  const month = { start: monthStart.getTime(), end: monthEnd.getTime() };
  const offsets = gameOffsetsMs(payload);
  const result: Occurrence[] = [];
  const add = (game: GameKey, name: string, kind: ChipKind, identity: string, row: CalendarRow | null, siblings: CalendarRow[] = []): Push =>
    (start, end, projected) => {
      if ((end > month.start) && (start < month.end)) {
        result.push({ game, name, kind, start, end, projected, identity, row, done: doneByAll(row, siblings, start, projected) });
      }
    };
  for (const game of payload.games) {
    const byKey = rowsByKey(payload.items[game.key] ?? []);
    const rows = [...byKey.values()].map((siblings) => siblings[0]);
    const push = (row: CalendarRow, identity: string): Push =>
      add(game.key, row.name, kindOf(row.category), identity, row, byKey.get(row.key));
    rowOccurrences(push, game.key, rows, month, offsets[game.key] ?? 0);
    for (const span of payload.banners[game.key]?.calendar ?? []) {
      add(game.key, span.name, 'bn', `${game.key}:${span.name}`, null)(span.startTime * 1000, span.endTime * 1000, false);
    }
  }
  return result;
}

export interface DayChip {
  occurrence: Occurrence;
  label: string;
  title: string;
  /** only the end falls on this day: drawn as an outline */
  endOnly: boolean;
  /** when it starts and ends on this day, null when it does not */
  startsAt: number | null;
  endsAt: number | null;
}

interface DayRecord {
  occurrence: Occurrence;
  starts: boolean;
  ends: boolean;
  sameOccurrence: boolean;
  startsAt: number | null;
  endsAt: number | null;
}

function chipFor(record: DayRecord): DayChip {
  const { occurrence, starts, ends, sameOccurrence, startsAt, endsAt } = record;
  const name = occurrence.name;
  const note = occurrence.projected ? ' (projected from cadence)' : '';
  const times = { startsAt, endsAt };
  if (starts && ends) {
    return {
      occurrence,
      label: sameOccurrence ? name : `${name} refresh`,
      title: `${name}${note}: ${sameOccurrence ? 'starts and ends today' : 'refreshes today'}`,
      endOnly: false,
      ...times,
    };
  }
  if (starts) {
    return { occurrence, label: name, title: `${name}${note}: starts`, endOnly: false, ...times };
  }
  return { occurrence, label: `${name} ends`, title: `${name}${note}: ends`, endOnly: true, ...times };
}

/** One chip per item that starts or ends in [dayStart, dayEnd). Grouped by identity first: a recurring item's
    cycle N end and cycle N+1 start on one day are one chip, like a single occurrence starting and ending that day. */
export function dayChips(occurrences: Occurrence[], dayStart: number, dayEnd: number, showEnds: boolean): DayChip[] {
  const records = new Map<string, DayRecord>();
  for (const occurrence of occurrences) {
    const starts = (occurrence.start >= dayStart) && (occurrence.start < dayEnd);
    const ends = (occurrence.end >= dayStart) && (occurrence.end < dayEnd);
    if (!starts && !ends) {
      continue;
    }
    let record = records.get(occurrence.identity);
    if (record === undefined) {
      record = { occurrence, starts: false, ends: false, sameOccurrence: false, startsAt: null, endsAt: null };
      records.set(occurrence.identity, record);
    }
    if (starts) {
      record.startsAt = occurrence.start;
    }
    if (ends) {
      record.endsAt = occurrence.end;
    }
    record.sameOccurrence = record.sameOccurrence || (starts && ends);
    record.starts = record.starts || starts;
    record.ends = record.ends || ends;
  }
  return [...records.values()].filter((record) => showEnds || record.starts).map(chipFor);
}

export interface MonthFilter {
  /** "" for every game */
  game: GameKey | '';
  /** "" for every kind */
  kind: ChipKind | '';
  projected: boolean;
}

export function filterOccurrences(occurrences: Occurrence[], filter: MonthFilter): Occurrence[] {
  return occurrences.filter((occurrence) => ((filter.game === '') || (occurrence.game === filter.game))
    && ((filter.kind === '') || (occurrence.kind === filter.kind))
    && (filter.projected || !occurrence.projected));
}

export interface GridDay {
  day: number;
  start: number;
  end: number;
  today: boolean;
}

/** The month's days, Monday first, and how many blank cells come before the 1st. */
export function monthGrid(month: Date, today: Date): { blanks: number; days: GridDay[] } {
  const year = month.getFullYear();
  const index = month.getMonth();
  const todayStart = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const count = new Date(year, index + 1, 0).getDate();
  const days: GridDay[] = [];
  for (let day = 1; day <= count; day++) {
    const start = new Date(year, index, day).getTime();
    days.push({ day, start, end: new Date(year, index, day + 1).getTime(), today: start === todayStart });
  }
  return { blanks: (new Date(year, index, 1).getDay() + 6) % 7, days };
}
