/* The accounts of every automaton as last read, for whatever shows them (the Run tab, the queue, the launch dialog).
   Kept in the browser, so they show at once on the next visit; a list stays until a newer one replaces it. */

import { SvelteMap } from 'svelte/reactivity';
import type { AccountList } from '../settings/settingsSession';
import { storageGet, storageSet } from '../storage';

const STORAGE_KEY = 'ua_automaton_accounts';

function isList(value: unknown): value is AccountList {
  const list = value as Partial<AccountList> | null;
  return Array.isArray(list?.accounts) && (typeof list.active === 'string');
}

/** What an earlier visit kept; anything unreadable is dropped, since every list is read again anyway. */
export function parseLists(text: string | null): [string, AccountList][] {
  try {
    const saved = JSON.parse(text ?? '{}') as Record<string, unknown> | null;
    return Object.entries(saved ?? {}).filter((entry): entry is [string, AccountList] => isList(entry[1]));
  } catch {
    return [];
  }
}

const lists = new SvelteMap<string, AccountList>(parseLists(storageGet(STORAGE_KEY)));

function listKey(clientId: string, automaton: string): string {
  return `${clientId}/${automaton}`;
}

export function rememberAccounts(clientId: string, automaton: string, list: AccountList): void {
  lists.set(listKey(clientId, automaton), list);
  // the UIDs stay out of the browser's storage: only a fresh read is matched by them
  storageSet(STORAGE_KEY, JSON.stringify(Object.fromEntries(lists), (key, value: unknown) => (key === 'uid' ? undefined : value)));
}

/** undefined until the first read lands. */
export function knownAccounts(clientId: string, automaton: string): AccountList | undefined {
  return lists.get(listKey(clientId, automaton));
}

/** With several accounts, a step has to say which one it is for. */
export function hasSeveralAccounts(clientId: string, automaton: string): boolean {
  return (knownAccounts(clientId, automaton)?.accounts.length ?? 0) > 1;
}
