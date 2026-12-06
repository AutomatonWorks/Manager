/* What the month view's expanded day shows: the day's chips grouped by game (in the payload's game order), a
   type and time line per item, which items can be ticked done from there, and stepping a day back or forward.
   Times are milliseconds, days the browser's own. */

import { KINDS, type DayChip, type Occurrence } from './calendarMonth';
import { LOCALE } from './calendarRows';
import type { CalendarRow, GameInfo, GameKey } from './calendarTypes';

export interface DayGroup {
  game: GameKey;
  label: string;
  chips: DayChip[];
}

export function groupByGame(chips: DayChip[], games: GameInfo[]): DayGroup[] {
  return games
    .map((game) => ({ game: game.key, label: game.label, chips: chips.filter((chip) => chip.occurrence.game === game.key) }))
    .filter((group) => group.chips.length > 0);
}

export function clockTime(ms: number): string {
  return new Date(ms).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' });
}

/** "starts 10:00", "ends 03:59", "10:00 - 20:00" (one occurrence inside the day) or "refreshes 04:00". */
export function chipTime(chip: DayChip): string {
  const { startsAt, endsAt } = chip;
  if ((startsAt !== null) && (endsAt !== null)) {
    return (startsAt < endsAt) ? `${clockTime(startsAt)} - ${clockTime(endsAt)}` : `refreshes ${clockTime(startsAt)}`;
  }
  if (startsAt !== null) {
    return `starts ${clockTime(startsAt)}`;
  }
  return `ends ${clockTime(endsAt ?? chip.occurrence.end)}`;
}

export function chipKind(chip: DayChip): string {
  const label = KINDS.find(([kind]) => kind === chip.occurrence.kind)?.[1] ?? '';
  return chip.occurrence.projected ? `${label} (projected)` : label;
}

/** The row to tick done from this occurrence: only the row's own current window, since done completes that one
    occurrence; a projected or other cycle, or a banner window, has none. */
export function doneRowOf(occurrence: Occurrence): CalendarRow | null {
  const row = occurrence.row;
  if ((row === null) || occurrence.projected || (occurrence.start !== (row.startTime * 1000))) {
    return null;
  }
  return row;
}

/** The start of the day `by` days from the one starting at dayStart (DST-safe: calendar days, not 24h steps). */
export function shiftDay(dayStart: number, by: number): number {
  const day = new Date(dayStart);
  return new Date(day.getFullYear(), day.getMonth(), day.getDate() + by).getTime();
}

export function dayTitle(dayStart: number): string {
  return new Date(dayStart).toLocaleDateString(LOCALE, { weekday: 'long', day: 'numeric', month: 'long' });
}
