/* The calendar's live data and the actions on it: GET /api/calendar polled like the clients, one pass at a time,
   with countdowns ticking off live's clock instead of a refetch. A failed poll keeps what is on screen: unknown is
   not empty. Every failed action shows the server's reason. */

import { tick } from 'svelte';
import { SvelteSet } from 'svelte/reactivity';
import { errorText } from '../api';
import {
  deleteItem,
  fetchCalendar,
  refreshCalendar,
  revertItem,
  setDone,
  setSnooze,
} from './calendarApi';
import { setTracking } from './accounts/calendarAccountsApi';
import { doneBody } from './tracking/calendarDone';
import { doneChange, patchRow, snoozeChange, type RowChange } from './tracking/calendarEdits';
import { linkItems, unlinkItem } from './editing/calendarFiltersApi';
import { currentWeekStart } from './calendarReset';
import type { CalendarPayload, CalendarRow, GameInfo, GameKey } from './calendarTypes';
import { askConfirm, showMessage, toast } from '../dialogs/dialogs.svelte';
import { live } from '../dashboard/live.svelte';

const POLL_MS = 8000;

export const calendar = $state({
  payload: null as CalendarPayload | null,
  /** the first answer landed, success or failure */
  loaded: false,
  /** the last poll's failure, '' once one succeeds */
  error: '',
  /** a Refresh (every source fetched now) is under way */
  refreshing: false,
  /** the lists also show the items a HIDE rule catches, marked hidden */
  showHidden: false,
});

let running: Promise<void> | null = null;
let again = false;
let pendingFilter: string | null = null;
let savingFilter = false;
// edits on their way to the server, and how many have started or landed: a poll that overlaps one carries the old row
let editsOut = 0;
let editStamp = 0;
// the last edit sent, settled or not: the next one waits for it, or a quick Restore could overtake a slow done
let lastSent: Promise<unknown> = Promise.resolve();
// the stored keys of the rows the user just acted on: their removal from a list is animated
const leaving = new SvelteSet<string>();

export function isLeaving(row: CalendarRow): boolean {
  return leaving.has(row.fileKey);
}

export function anyLeaving(): boolean {
  return leaving.size > 0;
}

async function pass(): Promise<void> {
  try {
    const previous = calendar.payload?.tracking;
    const stamp = editStamp;
    const payload = await fetchCalendar();
    if ((editsOut > 0) || (stamp !== editStamp)) {
      return;
    }
    if (savingFilter || (previous !== calendar.payload?.tracking)) {
      payload.tracking = calendar.payload?.tracking ?? payload.tracking;
    }
    calendar.payload = payload;
    calendar.error = '';
  } catch (error) {
    calendar.error = errorText(error);
  } finally {
    calendar.loaded = true;
  }
}

/** One pass at a time; a call that arrives mid-pass queues exactly one more, so a change is never dropped. */
export function reloadCalendar(): Promise<void> {
  if (running !== null) {
    again = true;
    return running;
  }
  running = (async () => {
    try {
      await pass();
      while (again) {
        again = false;
        await pass();
      }
    } finally {
      running = null;
      again = false;
    }
  })();
  return running;
}

async function reloadAfterAction(): Promise<void> {
  live.busy = true;
  try {
    await reloadCalendar();
  } finally {
    live.busy = false;
  }
}

/** Starts the poll; returns the teardown. */
export function startCalendar(): () => void {
  void reloadCalendar();
  const poll = setInterval(() => void reloadCalendar(), POLL_MS);
  return () => clearInterval(poll);
}

export function gameInfo(game: GameKey): GameInfo | undefined {
  return calendar.payload?.games.find((info) => info.key === game);
}

export function offsetHours(game: GameKey): number {
  return gameInfo(game)?.resetUtcOffsetHours ?? 0;
}

async function attempt(failTitle: string, work: () => Promise<unknown>, done: string | null): Promise<boolean> {
  try {
    await work();
  } catch (error) {
    await showMessage(failTitle, errorText(error));
    return false;
  }
  if (done !== null) {
    toast(done);
  }
  await reloadAfterAction();
  return true;
}

/** `attempt` for something that takes the row off the list it is on. */
async function attemptLeaving(row: CalendarRow, failTitle: string, work: () => Promise<unknown>, done: string | null): Promise<boolean> {
  leaving.add(row.fileKey);
  try {
    const ok = await attempt(failTitle, work, done);
    await tick();
    return ok;
  } finally {
    leaving.delete(row.fileKey);
  }
}

/** Shows the change at once and sends it after; a refusal puts the row back before saying why. */
function editRow(row: CalendarRow, change: RowChange, failTitle: string, send: () => Promise<unknown>, done: string | null): Promise<boolean> {
  return attemptLeaving(row, failTitle, async () => {
    editsOut += 1;
    editStamp += 1;
    const before = patchRow(calendar.payload, row, change);
    const sent = lastSent.then(send);
    lastSent = sent.catch(() => undefined);
    try {
      await sent;
    } catch (error) {
      if (before !== null) {
        patchRow(calendar.payload, row, before);
      }
      throw error;
    } finally {
      editsOut -= 1;
      editStamp += 1;
    }
  }, done);
}

/** Complete or restore any item, whatever its category or source. */
export function markDone(row: CalendarRow, done: boolean): Promise<boolean> {
  const weekStart = currentWeekStart(offsetHours(row.game), Date.now() / 1000);
  const body = doneBody(row, done, weekStart);
  return editRow(
    row,
    doneChange(done),
    done ? "Couldn't mark the item done" : "Couldn't restore the item",
    () => setDone(body),
    done ? 'done' : 'restored',
  );
}

/** until: unix time; null unsnoozes. */
export function snooze(row: CalendarRow, until: number | null): Promise<boolean> {
  return editRow(
    row,
    snoozeChange(until),
    until ? "Couldn't snooze the item" : "Couldn't unsnooze the item",
    () => setSnooze(row.fileKey, row.account, until),
    until ? null : 'unsnoozed',
  );
}

export async function revert(row: CalendarRow): Promise<boolean> {
  const ok = await askConfirm(
    'Revert to the original?',
    `Put "${row.name}" back to what its source says? Your edits to it are dropped and the source updates it again.`,
    'Revert',
  );
  if (!ok) {
    return false;
  }
  return attempt("Couldn't revert the item", () => revertItem(row.fileKey), 'reverted');
}

/** A user item is deleted; any other is only marked done, since its source would bring it back. For the item
    modal's delete button. */
export async function removeItem(row: CalendarRow): Promise<boolean> {
  const isUser = row.origin === 'user';
  const verb = isUser ? 'Delete' : 'Mark done';
  const question = isUser
    ? `Delete "${row.name}"?`
    : `Mark "${row.name}" done? It'll reappear via Completed > restore.`;
  if (!(await askConfirm(`${verb}?`, question, verb))) {
    return false;
  }
  return attemptLeaving(
    row,
    isUser ? "Couldn't delete the item" : "Couldn't mark the item done",
    () => deleteItem(row.fileKey, row.account),
    isUser ? 'deleted' : 'done',
  );
}

/** Fetches every source now. */
export async function refreshNow(): Promise<void> {
  calendar.refreshing = true;
  try {
    calendar.payload = await refreshCalendar();
    calendar.error = '';
    toast('calendar refreshed');
  } catch (error) {
    await showMessage("Couldn't refresh the calendar", errorText(error));
  } finally {
    calendar.refreshing = false;
  }
}

/** The Tracking filter, saved on the server for every device; shown at once, put back if the server refuses. */
export async function changeTracking(account: string): Promise<void> {
  const payload = calendar.payload;
  if (payload === null) {
    return;
  }
  pendingFilter = account;
  payload.tracking = account;
  if (savingFilter) {
    return;
  }
  savingFilter = true;
  try {
    while (pendingFilter !== null) {
      const selection = pendingFilter;
      pendingFilter = null;
      await setTracking(selection);
    }
  } catch (error) {
    pendingFilter = null;
    savingFilter = false;
    await reloadCalendar();
    await showMessage("Couldn't change the Account filter", errorText(error));
    return;
  }
  savingFilter = false;
}


/** "Mark as duplicate": the two items are one event; the Ennead one is shown, the API one kept as its twin. */
export function linkSame(row: CalendarRow, other: CalendarRow): Promise<boolean> {
  return attempt("Couldn't link the items", () => linkItems(row.fileKey, other.fileKey), 'linked');
}

export function unlinkSame(row: CalendarRow): Promise<boolean> {
  return attempt("Couldn't unlink the items", () => unlinkItem(row.fileKey), 'unlinked');
}
