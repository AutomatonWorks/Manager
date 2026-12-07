/* An account's locks as the automaton reports them (the "locks" settings op): whether today's dailies are done, and
   which lock stops a macro right now. No DOM and no requests here, so all of it is testable. */

import type { AutomatonEntry, LockDef } from './api';

export interface LockState {
  id: string;
  held: boolean;
  ignored: boolean;
  /** the automaton would refuse or skip because of this lock right now */
  blocks: boolean;
  /** epoch seconds, null when the lock has no set end */
  unlocksAt: number | null;
  count: number;
  countMax: number;
}

export interface MacroLock {
  id: string;
  lock: string;
  blocks: boolean;
}

export interface AccountLocks {
  locks: LockState[];
  macros: MacroLock[];
}

const DAILIES_LOCK = 'Dailies';

/** Only an automaton built with the locks op is asked; an older one has no lock info at all. */
export function offersLocks(entry: AutomatonEntry | undefined): boolean {
  return entry?.manifest?.remoteOps.includes('locks') ?? false;
}

/** Today's dailies (and so the coffee) are done for the account, as the automaton sees it. */
export function dailiesLocked(locks: AccountLocks | null): boolean {
  return locks?.locks.some((lock) => (lock.id === DAILIES_LOCK) && lock.blocks) ?? false;
}

/** The lock that stops the macro right now, or null when it would run. */
export function blockingLock(locks: AccountLocks | null, macroId: string): LockState | null {
  const macro = locks?.macros.find((candidate) => (candidate.id === macroId) && candidate.blocks);
  if ((locks === null) || (macro === undefined)) {
    return null;
  }
  const state = locks.locks.find((lock) => lock.id === macro.lock);
  return state ?? { id: macro.lock, held: true, ignored: false, blocks: true, unlocksAt: null, count: 0, countMax: 0 };
}

/** The question before a locked macro, its period from the lock's reset kind (the manifest's lock catalog); a
    cooldown, or a lock the catalog does not list, says when it is free again instead, in the viewer's time zone. */
export function lockedRunText(label: string, reset: LockDef['reset'] | undefined, unlocksAt: number | null): string {
  if (reset === 'weekly') {
    return `${label} is already done for the week. Run anyway?`;
  }
  if (reset === 'daily') {
    return `${label} is already done for today. Run anyway?`;
  }
  const question = `${label} is already done. Run anyway?`;
  if (unlocksAt === null) {
    return question;
  }
  const free = new Date(unlocksAt * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  return `${question}\nFree again at ${free}`;
}
