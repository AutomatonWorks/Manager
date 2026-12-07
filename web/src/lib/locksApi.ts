/* The locks of an account, fetched through the "settings" command, and the warning before a macro its lock stops:
   the user may run it anyway, and the run then carries ignoreLocks. Lock info is a nicety: when it cannot be read,
   nothing is asked and the run goes as it always did. */

import { sendCommand, type AutomatonEntry } from './api';
import { askConfirm } from './dialogs.svelte';
import { blockingLock, lockedRunText, offersLocks, type AccountLocks } from './locks';
import { loadAccounts } from './settingsSession';

/** run: nothing stops it; runAnyway: past its lock; cancel: the user kept the lock */
export type LockAnswer = 'run' | 'runAnyway' | 'cancel';

/** The account's locks, or null when the automaton has no locks op or they could not be read. */
export async function fetchLocks(clientId: string, entry: AutomatonEntry, account: string): Promise<AccountLocks | null> {
  if ((!offersLocks(entry)) || (account === '')) {
    return null;
  }
  try {
    const result = await sendCommand(clientId, 'settings', { automaton: entry.id, request: { op: 'locks', account } });
    if ((!result.ok) || (!Array.isArray(result.locks)) || (!Array.isArray(result.macros))) {
      return null;
    }
    return { locks: result.locks as AccountLocks['locks'], macros: result.macros as AccountLocks['macros'] };
  } catch {
    return null;
  }
}

/** Asks before a macro its lock stops; anything else runs without a question. */
export async function askPastLock(locks: AccountLocks | null, entry: AutomatonEntry, macroId: string): Promise<LockAnswer> {
  const lock = blockingLock(locks, macroId);
  if (lock === null) {
    return 'run';
  }
  const label = entry.manifest?.macros.find((macro) => macro.id === macroId)?.label ?? macroId;
  const reset = entry.manifest?.locks.find((definition) => definition.id === lock.id)?.reset;
  const anyway = await askConfirm('Already done', lockedRunText(label, reset, lock.unlocksAt), 'Run anyway', 'Cancel');
  return anyway ? 'runAnyway' : 'cancel';
}

/** A plain macro run from the Run tab: it runs on the automaton's active account, so that account's locks count. */
export async function macroLockAnswer(clientId: string, entry: AutomatonEntry, macroId: string): Promise<LockAnswer> {
  if (!offersLocks(entry)) {
    return 'run';
  }
  let account: string;
  try {
    account = (await loadAccounts(clientId, entry.id)).active;
  } catch {
    return 'run';
  }
  return askPastLock(await fetchLocks(clientId, entry, account), entry, macroId);
}
