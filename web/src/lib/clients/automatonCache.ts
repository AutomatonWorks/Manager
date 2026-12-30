/* What the stage pickers and the lock warning read from an automaton, kept for five minutes so the Run click finds it
   ready: hovering Run warms the picked automaton (warmAutomaton). Only answers worth keeping are kept; a
   failure, a missing reading or a missing lock list is asked again next time. A write to an account forgets that
   account's values, and starting a run forgets the automaton's locks, the two things a user changes on purpose. The
   settings editor shares in-flight reads but always bypasses completed entries. */

import type { AutomatonEntry } from '../api';
import { fetchHsrPrefill, isHsr, type HsrPrefill } from '../hsr/hsrPower';
import type { AccountLocks } from '../locks/locks';
import { fetchLocks } from '../locks/locksApi';
import { accountUid, loadAccounts, readAccount, type AccountList, type AccountResponse, type AccountValues } from '../settings/settingsSession';
import { fetchPrefill, fetchStages, type Prefill, type StageTypeInfo } from '../stages/stageApi';
import { rememberAccounts } from './accountLists.svelte';

export const CACHE_TTL_MS = 5 * 60 * 1000;

interface Kept {
  at: number;
  value: Promise<unknown>;
  pending: boolean;
}

const kept = new Map<string, Kept>();

function automatonKey(clientId: string, automaton: string): string {
  return `${clientId}\u0000${automaton}\u0000`;
}

/** The kept answer while it is fresh, else a new load; `keep` says whether an answer is worth keeping. */
function remember<T>(key: string, load: () => Promise<T>, keep: (value: T) => boolean = () => true, fresh = false): Promise<T> {
  const found = kept.get(key);
  if (found && (found.pending || (!fresh && ((Date.now() - found.at) < CACHE_TTL_MS)))) {
    return found.value as Promise<T>;
  }
  const value = load();
  const item = { at: Date.now(), value, pending: true };
  kept.set(key, item);
  value.then(
    (answer) => {
      item.pending = false;
      if (!keep(answer) && (kept.get(key)?.value === value)) {
        kept.delete(key);
      }
    },
    () => {
      if (kept.get(key)?.value === value) {
        kept.delete(key);
      }
    },
  );
  return value;
}

async function readAccounts(clientId: string, automaton: string, includeFirst = false): Promise<AccountResponse> {
  const list = await loadAccounts(clientId, automaton, includeFirst);
  rememberAccounts(clientId, automaton, { accounts: list.accounts, active: list.active });
  return list;
}

export function editorAccounts(clientId: string, automaton: string, includeFirst: boolean): Promise<AccountResponse> {
  const key = automatonKey(clientId, automaton) + 'accounts';
  return remember(key, () => readAccounts(clientId, automaton, includeFirst), undefined, true);
}

/** Fresh enough to run on; what only shows the accounts reads knownAccounts instead. */
export function cachedAccounts(clientId: string, automaton: string): Promise<AccountList> {
  return remember(automatonKey(clientId, automaton) + 'accounts', () => readAccounts(clientId, automaton));
}

export function cachedValues(clientId: string, automaton: string, account: string, fresh = false): Promise<AccountValues> {
  return remember(`${automatonKey(clientId, automaton)}values\u0000${account}`, () => readAccount(clientId, automaton, account), undefined, fresh);
}

export function cachedLocks(clientId: string, entry: AutomatonEntry, account: string): Promise<AccountLocks | null> {
  return remember(`${automatonKey(clientId, entry.id)}locks\u0000${account}`, () => fetchLocks(clientId, entry, account), (locks) => locks !== null);
}

export function cachedStages(clientId: string, automaton: string): Promise<StageTypeInfo[]> {
  return remember(automatonKey(clientId, automaton) + 'stages', () => fetchStages(clientId, automaton));
}

export function cachedPrefill(uid: string): Promise<Prefill> {
  return remember(`zzz-prefill\u0000${uid}`, () => fetchPrefill(uid), (reading) => reading.available);
}

export function cachedHsrPrefill(uid: string): Promise<HsrPrefill> {
  return remember(`hsr-prefill\u0000${uid}`, () => fetchHsrPrefill(uid), (reading) => reading.available);
}

/** A targeted run can change the active account while the dashboard stays open. */
export function forgetAccounts(clientId: string, automaton: string): void {
  kept.delete(automatonKey(clientId, automaton) + 'accounts');
}

/** After a write to the account: its next read must show what was written. */
export function forgetValues(clientId: string, automaton: string, account: string): void {
  kept.delete(`${automatonKey(clientId, automaton)}values\u0000${account}`);
}

/** After a run starts: it may take or free a lock. */
export function forgetLocks(clientId: string, automaton: string): void {
  const prefix = automatonKey(clientId, automaton) + 'locks';
  for (const key of [...kept.keys()]) {
    if (key.startsWith(prefix)) {
      kept.delete(key);
    }
  }
}

/** Everything, for the tests. */
export function forgetAll(): void {
  kept.clear();
}

/** Loads ahead what the Run click will need for the picked automaton: its accounts, the active account's values and
    locks, and the stage catalog and battery reading of the picker it opens. Nothing waits on it and nothing fails. */
export function warmAutomaton(clientId: string, entry: AutomatonEntry | undefined): void {
  const manifest = entry?.manifest;
  if ((entry === undefined) || (manifest === undefined)) {
    return;
  }
  const hsr = isHsr(manifest);
  const picksStages = manifest.macros.some((macro) => macro.stagePicker !== null);
  void cachedAccounts(clientId, entry.id)
    .then(({ accounts, active }) => {
      if (hsr) {
        void cachedHsrPrefill(accountUid(accounts, active));
      } else if (picksStages) {
        void cachedPrefill(accountUid(accounts, active));
      }
      if (active !== '') {
        void cachedValues(clientId, entry.id, active).catch(() => undefined);
        void cachedLocks(clientId, entry, active);
      }
    })
    .catch(() => undefined);
  if (picksStages && !hsr) {
    void cachedStages(clientId, entry.id).catch(() => undefined);
  }
}
