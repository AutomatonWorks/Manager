/* What the month view's expanded day shows: the day's chips grouped by game (in the payload's game order) and then
   by account (the payload's tracked accounts, each with its own done toggle), a type and time line per item, which
   items can be ticked done from there, and stepping a day back or forward. A banner window belongs to no account:
   it is listed under its game, before the accounts. Times are milliseconds, days the browser's own. */

import { KINDS, type ChipKind, type DayChip, type MonthFilter, type Occurrence } from '../month/calendarMonth';
import { LOCALE } from '../rows/calendarRows';
import type { CalendarPayload, CalendarRow, GameKey, TrackedAccount } from '../calendarTypes';

export interface DayAccountItem {
  chip: DayChip;
  /** this account's row to tick done from here, null where done does not apply */
  doneRow: CalendarRow | null;
}

export interface DayAccountGroup {
  account: TrackedAccount;
  items: DayAccountItem[];
}

export interface DayGroup {
  game: GameKey;
  label: string;
  /** chips of no account: banner windows */
  shared: DayChip[];
  accounts: DayAccountGroup[];
}

function accountGroup(account: TrackedAccount, chips: DayChip[], rows: CalendarRow[]): DayAccountGroup {
  const own = rows.filter((row) => row.account === account.id);
  const items = chips
    .filter((chip) => own.some((row) => row.fileKey === chip.occurrence.row?.fileKey))
    .map((chip) => ({ chip, doneRow: doneRowOf(chip.occurrence, own) }));
  return { account, items };
}

export function groupByGame(chips: DayChip[], payload: CalendarPayload): DayGroup[] {
  return payload.games
    .map((game) => {
      const gameChips = chips.filter((chip) => chip.occurrence.game === game.key);
      const rows = payload.items[game.key] ?? [];
      return {
        game: game.key,
        label: game.label,
        shared: gameChips.filter((chip) => chip.occurrence.row === null),
        accounts: (payload.accounts[game.key] ?? [])
          .map((account) => accountGroup(account, gameChips, rows))
          .filter((group) => group.items.length > 0),
      };
    })
    .filter((group) => (group.shared.length > 0) || (group.accounts.length > 0));
}

export function clockTime(ms: number): string {
  return new Date(ms).toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' });
}

export interface ChipTime {
  /** what happens at that time, '' for a range */
  label: string;
  time: string;
}

/** Starts, Ends or Refreshes with its time, or the range of an occurrence that fits inside the day. */
export function chipTime(chip: DayChip): ChipTime {
  const { startsAt, endsAt } = chip;
  if ((startsAt !== null) && (endsAt !== null)) {
    return (startsAt < endsAt)
      ? { label: '', time: `${clockTime(startsAt)} - ${clockTime(endsAt)}` }
      : { label: 'Refreshes', time: clockTime(startsAt) };
  }
  if (startsAt !== null) {
    return { label: 'Starts', time: clockTime(startsAt) };
  }
  return { label: 'Ends', time: clockTime(endsAt ?? chip.occurrence.end) };
}

export function kindLabel(kind: ChipKind): string {
  return KINDS.find(([each]) => each === kind)?.[1] ?? '';
}

/** What the month's filters leave out of the day, in words. The game is not here: its own buttons show it. */
export function activeFilters(filter: MonthFilter, showEnds: boolean): string[] {
  const active = (filter.kind === '') ? [] : [`${kindLabel(filter.kind)} only`];
  if (!showEnds) {
    active.push('End dates hidden');
  }
  if (!filter.projected) {
    active.push('Projected hidden');
  }
  return active;
}

/** One account's row to tick done from this occurrence: only the item's own current window, since done completes
    that one occurrence; a projected or other cycle, or a banner window, has none. */
export function doneRowOf(occurrence: Occurrence, accountRows: CalendarRow[]): CalendarRow | null {
  const item = occurrence.row;
  if ((item === null) || occurrence.projected) {
    return null;
  }
  return accountRows.find((row) => (row.fileKey === item.fileKey) && !row.preview && ((row.startTime * 1000) === occurrence.start)) ?? null;
}

/** The start of the day `by` days from the one starting at dayStart (DST-safe: calendar days, not 24h steps). */
export function shiftDay(dayStart: number, by: number): number {
  const day = new Date(dayStart);
  return new Date(day.getFullYear(), day.getMonth(), day.getDate() + by).getTime();
}

export function dayTitle(dayStart: number, width: 'long' | 'short' = 'long'): string {
  return new Date(dayStart).toLocaleDateString(LOCALE, { weekday: width, day: 'numeric', month: width });
}
