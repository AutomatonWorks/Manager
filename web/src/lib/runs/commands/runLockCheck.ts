/* The lock check before a plain run from the Run tab: the run uses the automaton's active account, so that account's
   locks count. Read through automatonCache, so a card the pointer already crossed answers at once. */

import type { AutomatonEntry } from '../../api';
import { cachedAccounts, cachedLocks } from '../../clients/automatonCache';
import { offersLocks, type RunTarget } from '../../locks/locks';
import { askPastLock, type LockAnswer } from '../../locks/locksApi';

export async function runLockAnswer(clientId: string, entry: AutomatonEntry, target: RunTarget, selected?: string): Promise<LockAnswer> {
  if (!offersLocks(entry)) {
    return 'run';
  }
  let account: string;
  try {
    account = selected ?? (await cachedAccounts(clientId, entry.id)).active;
  } catch {
    return 'run';
  }
  return askPastLock(await cachedLocks(clientId, entry, account), entry, target);
}
