/* What the month view's expanded day shows: the day's chips grouped by game (in the payload's game order) and then
   by account (the payload's tracked accounts, each with its own done toggle), a type and time line per item, which
   items can be ticked done from there, and stepping a day back or forward. A banner window belongs to no account:
   it is listed under its game, before the accounts. Times are milliseconds, days the browser's own. */

import { KINDS, type DayChip, type Occurrence } from '../month/calendarMonth';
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

export function dayTitle(dayStart: number): string {
  return new Date(dayStart).toLocaleDateString(LOCALE, { weekday: 'long', day: 'numeric', month: 'long' });
}
