/* Events & Reminders accounts (server/routes/CalendarTracking.py): which accounts each game's card tracks, and the
   Tracking filter. Every failure throws an ApiError with the server's reason. */

import { request } from '../../api';
import type { AccountsReport, GameKey } from '../calendarTypes';

function put<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function fetchAccounts(): Promise<AccountsReport> {
  return request<AccountsReport>('/api/calendar/accounts');
}

export function setAccountTracked(game: GameKey, account: string, tracked: boolean): Promise<AccountsReport> {
  return put<AccountsReport>('/api/calendar/accounts', { game, account, tracked });
}

/** The game's accounts in their new order (Manage's arrows): how they list and how the card orders its sections. */
export function setAccountOrder(game: GameKey, accounts: string[]): Promise<AccountsReport> {
  return put<AccountsReport>('/api/calendar/accounts/order', { game, accounts });
}

/** account: one tracked account's id, "" for every account. */
export async function setTracking(account: string): Promise<void> {
  await put<{ tracking: string }>('/api/calendar/tracking', { account });
}
