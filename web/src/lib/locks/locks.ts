/* An account's locks as the automaton reports them (the "locks" settings op): whether today's dailies are done, and
   which lock stops a launch mode or a macro right now. No DOM and no requests here, so all of it is testable. */

import type { AutomatonEntry, LockDef } from '../api';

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

export interface ModeLock {
  key: string;
  lock: string;
  blocks: boolean;
}

export interface MacroLock {
  id: string;
  lock: string;
  blocks: boolean;
}

export interface AccountLocks {
  locks: LockState[];
  modes: ModeLock[];
  macros: MacroLock[];
}

/** What a run starts: a launch mode (by key) or a macro (by id). */
export interface RunTarget {
  kind: 'mode' | 'macro';
  id: string;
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

function tiedLock(locks: AccountLocks, target: RunTarget): string | undefined {
  if (target.kind === 'mode') {
    return locks.modes.find((mode) => (mode.key === target.id) && mode.blocks)?.lock;
  }
  return locks.macros.find((macro) => (macro.id === target.id) && macro.blocks)?.lock;
}

/** The lock that stops the run right now, or null when it would run. */
export function blockingLock(locks: AccountLocks | null, target: RunTarget): LockState | null {
  const lockId = locks === null ? undefined : tiedLock(locks, target);
  if ((locks === null) || (lockId === undefined)) {
    return null;
  }
  const state = locks.locks.find((lock) => lock.id === lockId);
  return state ?? { id: lockId, held: true, ignored: false, blocks: true, unlocksAt: null, count: 0, countMax: 0 };
}

/** The label the user picked the run by. */
export function targetLabel(entry: AutomatonEntry, target: RunTarget): string {
  const manifest = entry.manifest;
  const named = target.kind === 'mode'
    ? manifest?.launchModes.find((mode) => mode.key === target.id)?.label
    : manifest?.macros.find((macro) => macro.id === target.id)?.label;
  return named ?? target.id;
}

/** The question before a locked run, its period from the lock's reset kind (the manifest's lock catalog); a
    cooldown, or a lock the catalog does not list, says when it is free again instead, in the viewer's time zone. */
export function lockedRunText(label: string, reset: LockDef['reset'] | undefined, unlocksAt: number | null): string {
  const quoted = `"${label}"`;
  if (reset === 'weekly') {
    return `${quoted} is already done for the week. Run anyway?`;
  }
  if (reset === 'daily') {
    return `${quoted} is already done for today. Run anyway?`;
  }
  const question = `${quoted} is already done. Run anyway?`;
  if (unlocksAt === null) {
    return question;
  }
  const free = new Date(unlocksAt * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  return `${question}\nFree again at ${free}`;
}
