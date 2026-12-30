/* Events & Reminders per account: the Tracking filter's options and what it lets through, and each card's account
   sections. ALL_ACCOUNTS shows every tracked account; the server already turns a stored filter whose account is no
   longer tracked into ALL_ACCOUNTS, and so does effectiveTracking for a payload that moved on since. */

import { effectiveFilter, includesAccount } from '../../accountFilter';
import type { DropdownOption } from '../../dialogs/dropdown';
import { GAME_TAG } from '../../gameTags';
import type { AllowedAccount, CalendarPayload, CalendarRow, TrackedAccount } from '../calendarTypes';

export const ALL_ACCOUNTS = '';

export interface TrackedEverywhere {
  account: TrackedAccount;
  /** Game tags in dashboard order. */
  games: string[];
}

export interface AccountSection {
  account: TrackedAccount;
  rows: CalendarRow[];
}

/** Every account some card tracks, in the order it first appears; the nameless one of a game without a HoYoLAB
    login is not an account the user can pick. */
export function trackedAccounts(payload: CalendarPayload): TrackedEverywhere[] {
  const byId = new Map<string, TrackedEverywhere>();
  for (const game of payload.games) {
    for (const account of payload.accounts[game.key] ?? []) {
      if (account.name === '') {
        continue;
      }
      const entry = byId.get(account.id) ?? { account, games: [] };
      entry.games.push(GAME_TAG[game.key]);
      byId.set(account.id, entry);
    }
  }
  return [...byId.values()];
}

/** The filter is offered only when more than one account is tracked anywhere. */
export function hasSeveralTracked(payload: CalendarPayload): boolean {
  return trackedAccounts(payload).length > 1;
}

export function effectiveTracking(payload: CalendarPayload): string {
  return effectiveFilter(trackedAccounts(payload).map((entry) => entry.account.id), payload.tracking);
}

/** What an account's section of the card shows: not done, soon, not ended, not hidden by a rule. */
export function isOpen(row: CalendarRow, now: number): boolean {
  return !row.done && row.soon && (row.endTime >= now) && !row.hidden;
}

export function openLabel(count: number): string {
  return `${count} open`;
}

function openCount(payload: CalendarPayload, now: number, account: string | null): number {
  return Object.values(payload.items)
    .flat()
    .filter((row) => ((account === null) || (row.account === account)) && isOpen(row, now))
    .length;
}

/** "All accounts" first (with a separator after it), then one option per tracked account: its games and its open
    items. */
export function trackingOptions(payload: CalendarPayload, now: number): DropdownOption[] {
  const all: DropdownOption = { id: ALL_ACCOUNTS, label: 'All accounts', count: openLabel(openCount(payload, now, null)), separator: true };
  const accounts = trackedAccounts(payload).map((entry) => ({
    id: entry.account.id,
    label: entry.account.name,
    badges: entry.games,
    count: openLabel(openCount(payload, now, entry.account.id)),
  }));
  return [all, ...accounts];
}

/** The payload narrowed to one account: its rows and its place in each card; every account for ALL_ACCOUNTS. */
export function scopedPayload(payload: CalendarPayload, tracking: string): CalendarPayload {
  if (tracking === ALL_ACCOUNTS) {
    return payload;
  }
  const keep = (rows: CalendarRow[]): CalendarRow[] => rows.filter((row) => includesAccount(tracking, row.account));
  return {
    ...payload,
    items: Object.fromEntries(Object.entries(payload.items).map(([game, rows]) => [game, keep(rows)])),
    accounts: Object.fromEntries(Object.entries(payload.accounts).map(([game, accounts]) => [game, accounts.filter((account) => includesAccount(tracking, account.id))])),
  };
}

/** One section per account, in the order given, with that account's rows. */
export function accountSections(accounts: TrackedAccount[], rows: CalendarRow[]): AccountSection[] {
  return accounts.map((account) => ({ account, rows: rows.filter((row) => row.account === account.id) }));
}

/** Manage's second line before the open count: "Zelda Lv42", or what of it is known. A nickname that only repeats
    the account's name is left out. */
export function accountWho(account: AllowedAccount): string {
  const nickname = (account.nickname ?? '').trim();
  const repeated = nickname.toLowerCase() === account.name.trim().toLowerCase();
  const level = (account.level === null) ? '' : `Lv${account.level}`;
  return [repeated ? '' : nickname, level].filter((part) => part !== '').join(' ');
}

/** The item modal's Accounts field: every account of the game, or one of them. */
export function itemAccountOptions(gameLabel: string, accounts: TrackedAccount[]): DropdownOption[] {
  const all: DropdownOption = { id: ALL_ACCOUNTS, label: `All ${gameLabel} accounts`, separator: true };
  return [all, ...accounts.map((account) => ({ id: account.id, label: account.name, description: account.nickname || undefined }))];
}

/** A user item may be tied to one account only where the game tracks several named ones. */
export function offersAccountChoice(accounts: TrackedAccount[]): boolean {
  return accounts.filter((account) => account.name !== '').length > 1;
}
