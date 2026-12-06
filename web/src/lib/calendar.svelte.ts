/* The calendar's live data and the actions on it: GET /api/calendar polled like the clients, one pass at a time,
   with countdowns ticking off live's clock instead of a refetch. A failed poll keeps what is on screen: unknown is
   not empty. Every failed action shows the server's reason. */

import { errorText } from './api';
import {
  deleteItem,
  fetchCalendar,
  fetchDiscrepancies,
  refreshCalendar,
  revertItem,
  setDone,
  setRegion,
  setSnooze,
} from './calendarApi';
import { setTracking } from './calendarAccountsApi';
import { doneBody } from './calendarDone';
import { linkItems, unlinkItem } from './calendarFiltersApi';
import { currentWeekStart } from './calendarReset';
import type { CalendarPayload, CalendarRow, Discrepancies, GameInfo, GameKey, Region } from './calendarTypes';
import { askConfirm, showMessage, toast } from './dialogs.svelte';
import { live } from './live.svelte';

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

async function pass(): Promise<void> {
  try {
    calendar.payload = await fetchCalendar();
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

async function attempt(failTitle: string, work: () => Promise<unknown>, done: string): Promise<boolean> {
  try {
    await work();
  } catch (error) {
    await showMessage(failTitle, errorText(error));
    return false;
  }
  toast(done);
  await reloadAfterAction();
  return true;
}

/** Complete or restore any item, whatever its category or source. */
export function markDone(row: CalendarRow, done: boolean): Promise<boolean> {
  const weekStart = currentWeekStart(offsetHours(row.game), Date.now() / 1000);
  return attempt(
    done ? "Couldn't mark the item done" : "Couldn't restore the item",
    () => setDone(doneBody(row, done, weekStart)),
    done ? 'done' : 'restored',
  );
}

/** until: unix time; null unsnoozes. */
export function snooze(row: CalendarRow, until: number | null): Promise<boolean> {
  return attempt(
    until ? "Couldn't snooze the item" : "Couldn't unsnooze the item",
    () => setSnooze(row.fileKey, row.account, until),
    until ? 'snoozed' : 'unsnoozed',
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
  return attempt(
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
  const was = payload.tracking;
  payload.tracking = account;
  try {
    await setTracking(account);
  } catch (error) {
    payload.tracking = was;
    await showMessage("Couldn't change the Tracking filter", errorText(error));
  }
}

export function changeRegion(game: GameKey, region: Region): Promise<boolean> {
  return attempt("Couldn't change the server region", () => setRegion(game, region), 'region saved');
}

/** null when it could not be read; the reason is shown. */
export async function loadDiscrepancies(): Promise<Discrepancies | null> {
  try {
    return await fetchDiscrepancies();
  } catch (error) {
    await showMessage("Couldn't read the discrepancies", errorText(error));
    return null;
  }
}

/** "Same as...": the two items are one event; the Ennead one is shown, the API one kept as its twin. */
export function linkSame(row: CalendarRow, other: CalendarRow): Promise<boolean> {
  return attempt("Couldn't link the items", () => linkItems(row.fileKey, other.fileKey), 'linked');
}

export function unlinkSame(row: CalendarRow): Promise<boolean> {
  return attempt("Couldn't unlink the items", () => unlinkItem(row.fileKey), 'unlinked');
}
