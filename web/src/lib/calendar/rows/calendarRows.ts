/* What a calendar row says and where it goes, from Ultra's calendar/rows.js and completed.js: the countdown text
   and its colour level, the date bubble, and which rows the compact card, Upcoming and Completed each list. */

import type { CalendarRow, Category, Level } from '../calendarTypes';

/** The one place the four categories and their display order are named: the card, Upcoming and Completed all
    iterate this list, so they can never drift into three orderings. */
export const CATEGORIES: readonly [Category, string][] = [
  ['notice', 'Notices'],
  ['challenge', 'Challenges'],
  ['event', 'Events'],
  ['reminder', 'Reminders'],
];

// dates and times always read in English, whatever locale the viewer's OS is set to
export const LOCALE = 'en-GB';

const DAY = 86400;
const HOUR = 3600;
const LAST = 2 ** 62;

/** "2d 5h" from a day up, "5h 07m" below it. */
export function calDelta(seconds: number): string {
  const days = Math.floor(seconds / DAY);
  const hours = Math.floor((seconds % DAY) / HOUR);
  const minutes = Math.floor((seconds % HOUR) / 60);
  return days ? `${days}d ${hours}h` : `${hours}h ${String(minutes).padStart(2, '0')}m`;
}

export type StatusKind = 'completed' | 'starts' | 'ends';

export interface RowStatus {
  text: string;
  level: Level;
  kind: StatusKind;
}

/** Urgent and warn measure closeness to a deadline, so a row that has not started yet is always plain: how close
    its start is decides whether it is shown at all (soon), not its colour. */
export function calStatus(row: CalendarRow, now: number): RowStatus {
  if (row.done) {
    return { text: 'completed', level: row.level, kind: 'completed' };
  }
  if (row.startTime > now) {
    return { text: `starts in ${calDelta(row.startTime - now)}`, level: 'normal', kind: 'starts' };
  }
  return { text: `ends in ${calDelta(row.endTime - now)}`, level: row.level, kind: 'ends' };
}

/** every countdown shares one look; end timers, the data that matters, get a box in their level colour */
export function timerClass(kind: StatusKind): string {
  return kind === 'ends' ? 'timer timer-end' : 'timer';
}

/** "Mon 8 Dec, 04:00" in the reader's own timezone. */
export function absDate(seconds: number): string {
  return new Date(seconds * 1000).toLocaleString(LOCALE, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/** The countdown says how long, the bubble says exactly when. */
export function windowTip(row: { startTime: number | null; endTime: number | null }): string {
  const parts = [];
  if (row.startTime) {
    parts.push(`Starts ${absDate(row.startTime)}`);
  }
  if (row.endTime) {
    parts.push(`Ends ${absDate(row.endTime)}`);
  }
  return parts.join('  -  ');
}

/** "08/12/2026 04:00 - 15/12/2026 04:00", the Completed modal's date line. */
export function windowDates(row: CalendarRow): string {
  const pad = (value: number): string => String(value).padStart(2, '0');
  const format = (seconds: number): string => {
    const date = new Date(seconds * 1000);
    return `${pad(date.getDate())}/${pad(date.getMonth() + 1)}/${date.getFullYear()}\u00a0${pad(date.getHours())}:${pad(date.getMinutes())}`;
  };
  return `${format(row.startTime)}\u00a0- ${format(row.endTime)}`;
}

const FIELD_LABELS: Record<string, string> = {
  category: 'type',
  name: 'name',
  start_time: 'start',
  end_time: 'end',
  multiplier: 'multiplier',
};

/** The bubble on the "edited" tag: which of the source's fields this item no longer follows. */
export function editedTip(row: CalendarRow): string {
  const fields = row.editedFields.map((field) => FIELD_LABELS[field] ?? field);
  return `Edited by you, so the source no longer updates it: ${fields.join(', ')}`;
}

/** A preview row's own key is a synthetic "<key>:next"; anything that edits the item needs the stored one. */
export function editTarget(row: CalendarRow): CalendarRow {
  return row.preview ? { ...row, key: row.fileKey } : row;
}

export interface CategorySection {
  category: Category;
  title: string;
  rows: CalendarRow[];
}

function sections(rows: CalendarRow[], sortKey: (row: CalendarRow) => number): CategorySection[] {
  const result: CategorySection[] = [];
  for (const [category, title] of CATEGORIES) {
    const inCategory = rows.filter((row) => row.category === category).sort((a, b) => sortKey(a) - sortKey(b));
    if (inCategory.length > 0) {
      result.push({ category, title, rows: inCategory });
    }
  }
  return result;
}

/** The compact card: what is active or starting soon. A one-shot item already past its own end (just restored
    from Completed) still passes `soon`, so it is left out explicitly instead of counting down negative. The
    server's order (by end) is kept. */
export function compactSections(rows: CalendarRow[], now: number): CategorySection[] {
  const shown = rows.filter((row) => !row.done && row.soon && (row.endTime >= now));
  return sections(shown, () => 0);
}

/** Upcoming: not done, not ended (those are Completed's) and not soon enough for the card, soonest start first. */
export function upcomingSections(rows: CalendarRow[], now: number): CategorySection[] {
  return sections(
    rows.filter((row) => !row.done && !row.soon && (row.endTime >= now)),
    (row) => row.startTime ?? row.endTime ?? 0,
  );
}

/** Completed: the done rows and the one-shot rows that ended without being done, which no other list shows (never
    a preview), soonest end first. */
export function completedSections(rows: CalendarRow[], now: number): CategorySection[] {
  return sections(
    rows.filter((row) => !row.preview && row.done && !(row.endTime < now)),
    (row) => row.endTime ?? row.startTime ?? LAST,
  );
}

/** Upcoming can only unsnooze; a row without the button keeps its slot when another row has one. */
export function canUnsnooze(row: CalendarRow): boolean {
  return row.snoozed && !row.preview;
}
