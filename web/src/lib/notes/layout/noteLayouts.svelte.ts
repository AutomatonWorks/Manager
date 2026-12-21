/* The per-device card widths the grips leave behind: one saved layout per "Cards per row". Until the first drag
   there is none and the grid in notes.css lays the cards out. */

import { addMissing, freezeShares, parseLayout, type Layout } from './noteWidths';
import { storageGet, storageRemove, storageSet } from '../../storage';

// per card (account and game); the per-game layouts of 'ua_note_widths_' are left behind
const KEY_PREFIX = 'ua_note_card_widths_';
const COLUMN_SETS = [1, 2, 3];
const RESET_SETS = [2, 3];

export const noteLayouts = $state<Record<number, Layout | null>>(
  Object.fromEntries(COLUMN_SETS.map((cols) => [cols, parseLayout(storageGet(KEY_PREFIX + cols))])),
);

export function saveLayout(cols: number): void {
  storageSet(KEY_PREFIX + cols, JSON.stringify(noteLayouts[cols]));
}

export function resetNoteWidths(): void {
  for (const cols of RESET_SETS) {
    noteLayouts[cols] = null;
    storageRemove(KEY_PREFIX + cols);
  }
}

/** The layout for `cols`, frozen from the cards' current widths when there is none yet, with an entry for every
    card on screen. */
export function ensureLayout(cols: number, widths: Record<string, number>, notesWidth: number): Layout {
  const current = noteLayouts[cols];
  const layout = current ?? freezeShares(widths, notesWidth);
  if (current === null) {
    noteLayouts[cols] = layout;
  }
  const held = noteLayouts[cols] ?? layout;
  addMissing(held, Object.keys(widths), cols);
  return held;
}
