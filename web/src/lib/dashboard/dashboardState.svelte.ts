/* What the dashboard remembers per client, and the only writer of it (Ultra's clients/state.js).

   It lives on the MANAGER (server/DashboardState.py), not in this tab: the dashboard is opened from whichever device
   is to hand, so a queue staged on the phone has to be there on the desktop. `board` is the working copy, hydrated
   from the server on every poll and pushed back on every change. */

import { request } from '../api';
import { showMessage } from '../dialogs/dialogs.svelte';
import type { SettingValues } from '../settings/settingsSchema';
import type { DismissedUpdates } from '../updates/updates';

const SAVE_DEBOUNCE_MS = 400;
// a request can hang with no error, and the client's next save waits for this one
const SAVE_TIMEOUT_MS = 10000;

/** A preset stage for the step's account, written by the agent right before the step runs. */
export interface QueuedPreset {
  account: string;
  values: SettingValues;
}

/** One staged step: an automaton and a launch mode key (never a macro: those run only now). */
export interface RunAccount {
  account?: string;
  accountName?: string;
}

export interface QueueStep extends RunAccount {
  automaton: string;
  mode: string;
  onFinish: string;
  /** Stays with this step even when a different step inherits the game's end action. */
  waitForUser?: boolean;
  /** the stage picked for it, as the picker said it */
  label?: string;
  preset?: QueuedPreset;
  /** switched off: it keeps its place in the queue and is never sent */
  disabled?: boolean;
}

/** The card's three dropdowns; mode is the picker value ('mode:<key>' or 'macro:<id>'). */
export interface Selection extends RunAccount {
  automaton?: string;
  mode?: string;
  onFinish?: string;
}

interface DashboardStateBody {
  dismissedManagerVersion?: string;
  clients: Record<string, {
    selection?: Selection; queue?: QueueStep[]; dismissedUpdates?: Record<string, string>; dismissedClientVersion?: string;
  }>;
}

export const board = $state({
  selection: {} as Record<string, Selection>,
  queue: {} as Record<string, QueueStep[]>,
  dismissedUpdates: null as DismissedUpdates | null,
});

// clients whose local edit has not landed yet, so the next poll does not overwrite it
const pending: Record<string, boolean> = {};
const timers: Record<string, ReturnType<typeof setTimeout>> = {};
// clientId -> edit counter, so a finished save only clears its own edit
const editSeq: Record<string, number> = {};
// clientId -> its last save: one at a time, or a slow one landing last would put older picks back
const saves: Record<string, Promise<void>> = {};

async function save(clientId: string, seq: number): Promise<void> {
  if (editSeq[clientId] !== seq) {
    // a later edit has its own save coming, with this one in it
    return;
  }
  try {
    await request(`/api/dashboard_state/${encodeURIComponent(clientId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ selection: $state.snapshot(board.selection[clientId] ?? {}), queue: $state.snapshot(board.queue[clientId] ?? []) }),
      signal: AbortSignal.timeout(SAVE_TIMEOUT_MS),
    });
    if (editSeq[clientId] === seq) {
      delete pending[clientId];
    }
  } catch (error) {
    // stays pending: the next poll must not overwrite the edit this device still holds
    if (editSeq[clientId] === seq) {
      void showMessage("Couldn't save", `The queue/selection for this client stayed on this device only: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
}

export function saveClientState(clientId: string): void {
  pending[clientId] = true;
  const seq = (editSeq[clientId] ?? 0) + 1;
  editSeq[clientId] = seq;
  clearTimeout(timers[clientId]);
  // debounced: picking through three dropdowns is one save, not three
  timers[clientId] = setTimeout(() => {
    saves[clientId] = (saves[clientId] ?? Promise.resolve()).then(() => save(clientId, seq));
  }, SAVE_DEBOUNCE_MS);
}

/** Call before asking for the state. The result tells which clients that answer may be too old for: a save had not
    landed when it was asked for, or there was an edit since, even one already saved. */
export function trackEdits(): (clientId: string) => boolean {
  const unsaved = { ...pending };
  const before = { ...editSeq };
  return (clientId) => (unsaved[clientId] === true) || (editSeq[clientId] !== before[clientId]);
}

/** A change made on another device shows up here on the next poll; skipped for a client edited meanwhile, so a slow
    round trip cannot undo a local pick. A client that is gone takes its pick and its queue with it. */
export function applyDashboardState(body: DashboardStateBody, keep: string[], editedSince: (clientId: string) => boolean): void {
  const dismissed: DismissedUpdates = { manager: body.dismissedManagerVersion, clients: {}, automatons: {} };
  for (const [clientId, entry] of Object.entries(body.clients)) {
    if (entry.dismissedClientVersion) {
      dismissed.clients[clientId] = entry.dismissedClientVersion;
    }
    if (entry.dismissedUpdates) {
      dismissed.automatons[clientId] = entry.dismissedUpdates;
    }
    if (editedSince(clientId)) {
      continue;
    }
    if ((entry.selection !== undefined) && (Object.keys(entry.selection).length > 0)) {
      board.selection[clientId] = entry.selection;
    }
    board.queue[clientId] = entry.queue ?? [];
  }
  board.dismissedUpdates = dismissed;
  for (const store of [board.selection, board.queue]) {
    for (const clientId of Object.keys(store)) {
      if (!keep.includes(clientId)) {
        delete store[clientId];
      }
    }
  }
}

export function fetchDashboardState(): Promise<DashboardStateBody> {
  return request<DashboardStateBody>('/api/dashboard_state');
}

export function queueOf(clientId: string): QueueStep[] {
  return board.queue[clientId] ?? [];
}

export function setQueue(clientId: string, steps: QueueStep[]): void {
  board.queue[clientId] = steps;
  saveClientState(clientId);
}

export function setSelection(clientId: string, selection: Selection): void {
  board.selection[clientId] = selection;
  saveClientState(clientId);
}
