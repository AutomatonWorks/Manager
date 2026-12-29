/* Events & Reminders accounts (server/routes/CalendarTracking.py): which accounts each game's card tracks, and the
   Tracking filter. Every failure throws an ApiError with the server's reason. */

import { request, sendJson } from '../../api';
import type { AccountsReport, GameKey } from '../calendarTypes';

export function fetchAccounts(): Promise<AccountsReport> {
  return request<AccountsReport>('/api/calendar/accounts');
}

export function setAccountTracked(game: GameKey, account: string, tracked: boolean): Promise<AccountsReport> {
  return sendJson<AccountsReport>('/api/calendar/accounts', 'PUT', { game, account, tracked });
}

/** The game's accounts in their new order (Manage's arrows): how they list and how the card orders its sections. */
export function setAccountOrder(game: GameKey, accounts: string[]): Promise<AccountsReport> {
  return sendJson<AccountsReport>('/api/calendar/accounts/order', 'PUT', { game, accounts });
}

/** account: one tracked account's id, "" for every account. */
export async function setTracking(account: string): Promise<void> {
  await sendJson<{ tracking: string }>('/api/calendar/tracking', 'PUT', { account });
}
