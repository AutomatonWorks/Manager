/* The "settings" command (one automaton's account settings, through the agent): accounts, read, write.
   A refusal throws with the automaton's own reason, so the editor shows it as it came. */

import { refusalText, sendCommand, type CommandResult } from '../api';
import type { SettingValues } from './settingsSchema';

export interface Account {
  canLogin?: boolean;
  id: string;
  name: string;
  /** its in-game UID when filled in on the PC; matches it to its HoYoLAB account */
  uid?: string;
}

/** An item count the automaton last read in game, so it may have changed since. */
export interface ItemCount {
  count: number;
  /** epoch seconds */
  at: number;
}

export type ItemCounts = Record<string, ItemCount | undefined>;

export interface AccountValues {
  values: SettingValues;
  /** absent from an automaton that keeps none */
  counts?: ItemCounts;
  /** changes held on the PC until the running macro ends */
  pending: boolean;
}

/** Who wrote a change, in the automaton's log. */
const SOURCE = 'dashboard';

async function ask(clientId: string, automaton: string, request: Record<string, unknown>): Promise<CommandResult> {
  const result = await sendCommand(clientId, 'settings', { automaton, request });
  if (!result.ok) {
    throw new Error(refusalText(result));
  }
  return result;
}

export interface AccountList {
  accounts: Account[];
  /** the account the automaton runs its macros on; the first one when an older automaton does not say */
  active: string;
}

/** '' for an account without a UID, or an older automaton that does not send it. */
export function accountUid(accounts: Account[], id: string): string {
  return accounts.find((account) => account.id === id)?.uid ?? '';
}

export interface AccountResponse extends AccountList {
  first?: AccountValues;
}

export async function loadAccounts(clientId: string, automaton: string, includeFirst = false): Promise<AccountResponse> {
  const result = await ask(clientId, automaton, includeFirst ? { op: 'accounts', includeFirst } : { op: 'accounts' });
  const accounts = (result.accounts as Account[] | undefined) ?? [];
  const named = accounts.find((account) => account.id === result.active);
  const first = result.first as AccountValues | undefined;
  return { accounts, active: named?.id ?? accounts[0]?.id ?? '', first };
}

export async function readAccount(clientId: string, automaton: string, account: string): Promise<AccountValues> {
  const result = await ask(clientId, automaton, { op: 'read', account });
  return { values: (result.values as SettingValues | undefined) ?? {}, counts: (result.counts as ItemCounts | undefined) ?? {}, pending: result.pending === true };
}

/** Returns "now", or "next_run" when a macro is running and the change waits for it. */
export async function writeAccount(clientId: string, automaton: string, account: string, values: SettingValues): Promise<string> {
  const result = await ask(clientId, automaton, { op: 'write', account, values, source: SOURCE });
  return String(result.applied ?? 'now');
}
