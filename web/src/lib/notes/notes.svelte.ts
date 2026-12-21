/* The notes' live data: GET /api/notes polled like the clients, one pass at a time. A failed poll keeps what is on
   screen: unknown is not empty. A snapshot older than ten minutes is not shown; the manager is asked for a poll
   instead (Ultra's renderNotes). */

import { errorText } from '../api';
import { toast, showMessage } from '../dialogs/dialogs.svelte';
import { live } from '../dashboard/live.svelte';
import { fetchNotes, fetchNotesColumns, refreshNotes, saveNotesOrder } from './notesApi';
import { ALL_ACCOUNTS } from './noteAccounts';
import { moveCard } from './layout/noteOrder';
import { clampColumns, isStale } from './notesLines';
import type { NotesPayload } from './notesTypes';
import { storageGet, storageSet } from '../storage';

const POLL_MS = 8000;
const DEFAULT_COLUMNS = 2;
const SPIN_HOLD_MS = 500;
const ACCOUNT_KEY = 'ua_notes_account';

export const notes = $state({
  payload: null as NotesPayload | null,
  /** the first answer landed, success or failure */
  loaded: false,
  /** the last poll's failure, '' once one succeeds */
  error: '',
  /** the Refresh button's spinner */
  refreshing: false,
  /** the Cards per row setting: a maximum, see notesCols */
  columns: DEFAULT_COLUMNS,
  /** the Account filter, kept on this device: an account id, or ALL_ACCOUNTS */
  account: storageGet(ACCOUNT_KEY) ?? ALL_ACCOUNTS,
});

export function setNotesAccount(account: string): void {
  notes.account = account;
  storageSet(ACCOUNT_KEY, account);
}

let running: Promise<void> | null = null;
let again = false;
let staleRefresh: Promise<void> | null = null;

// ask for a poll rather than spinning forever; guarded against a fetch storm
function refreshStale(): void {
  if (staleRefresh !== null) {
    return;
  }
  staleRefresh = refreshNotes()
    .then(() => reloadNotes())
    .catch(() => {
      // the spinner stays; the next poll retries
    })
    .finally(() => {
      staleRefresh = null;
    });
}

async function pass(): Promise<void> {
  try {
    notes.payload = await fetchNotes();
    notes.error = '';
    if (isStale(notes.payload.ageSeconds)) {
      refreshStale();
    }
  } catch (error) {
    notes.error = errorText(error);
  } finally {
    notes.loaded = true;
  }
}

/** One pass at a time; a call that arrives mid-pass queues exactly one more, so a change is never dropped. */
export function reloadNotes(): Promise<void> {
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

/** reloadNotes with the header's busy spinner, after something the user did. */
export async function reloadNotesAfterAction(): Promise<void> {
  live.busy = true;
  try {
    await reloadNotes();
  } finally {
    live.busy = false;
  }
}

/** Loads the saved Cards per row; the default stays when the route fails. Returns the value now in force. */
export async function loadNotesColumns(): Promise<number> {
  try {
    notes.columns = clampColumns(await fetchNotesColumns());
  } catch {
    // keeps the current value
  }
  return notes.columns;
}

/** The Refresh button: a poll cycle now, then the cards. */
export async function refreshNow(): Promise<void> {
  notes.refreshing = true;
  try {
    await refreshNotes();
    toast('notes refreshed');
    await reloadNotes();
  } catch (error) {
    await showMessage("Couldn't refresh the notes", errorText(error));
  } finally {
    setTimeout(() => {
      notes.refreshing = false;
    }, SPIN_HOLD_MS);
  }
}

/** A card dropped on another takes its slot: shown in its new place at once, then saved; a failed save puts the server's order back. */
export async function reorderNotes(dragged: string, target: string): Promise<void> {
  const payload = notes.payload;
  if (payload === null) {
    return;
  }
  const keys = moveCard(payload.cards.map((card) => card.key), dragged, target);
  const cards = keys.map((key) => payload.cards.find((card) => card.key === key));
  notes.payload = { ...payload, cards: cards.filter((card) => card !== undefined) };
  try {
    await saveNotesOrder(keys);
  } catch (error) {
    await showMessage("Couldn't save the card order", errorText(error));
  }
  await reloadNotes();
}

/** Starts the poll; returns the teardown. */
export function startNotes(): () => void {
  void loadNotesColumns();
  void reloadNotes();
  const poll = setInterval(() => void reloadNotes(), POLL_MS);
  return () => clearInterval(poll);
}
