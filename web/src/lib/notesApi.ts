/* The notes routes, from Ultra: /api/notes (one card per account and game), /api/refresh, /api/hidden_lines,
   /api/notes_columns and /api/poll_interval, plus /api/note_cards (which cards show). Every failure throws an
   ApiError with the server's reason. */

import { request } from './api';
import type { CardChange, CardChoiceGame, HiddenLineChange, HiddenLines, NoteCard, NotesPayload } from './notesTypes';

interface RawNotes {
  cards: NoteCard[];
  accounts: number;
  updated: number | null;
  age_seconds: number | null;
  last_error: string | null;
}

interface RawHiddenLines {
  labels: Record<string, string[]>;
  hidden: Record<string, string[]>;
  game_labels: Record<string, string>;
}

function sendJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export async function fetchNotes(): Promise<NotesPayload> {
  const raw = await request<RawNotes>('/api/notes');
  return {
    cards: raw.cards,
    accounts: raw.accounts,
    updated: raw.updated,
    ageSeconds: raw.age_seconds,
    lastError: raw.last_error,
  };
}

/** Asks the manager for a poll cycle now. */
export async function refreshNotes(): Promise<void> {
  await request<{ ok: boolean }>('/api/refresh', { method: 'POST' });
}

export async function fetchHiddenLines(): Promise<HiddenLines> {
  const raw = await request<RawHiddenLines>('/api/hidden_lines');
  return { labels: raw.labels, hidden: raw.hidden, gameLabels: raw.game_labels };
}

export async function setHiddenLine(change: HiddenLineChange): Promise<void> {
  await sendJson<{ ok: boolean }>('/api/hidden_lines', change);
}

export async function fetchNoteCards(): Promise<CardChoiceGame[]> {
  return (await request<{ games: CardChoiceGame[] }>('/api/note_cards')).games;
}

export async function setNoteCard(change: CardChange): Promise<void> {
  await sendJson<{ ok: boolean }>('/api/note_cards', change);
}

/** Saves the order the cards were dragged into, as card keys. */
export async function saveNotesOrder(keys: string[]): Promise<void> {
  await sendJson<{ ok: boolean }>('/api/notes_order', { keys });
}

export async function fetchNotesColumns(): Promise<number> {
  return (await request<{ columns: number }>('/api/notes_columns')).columns;
}

export async function saveNotesColumns(columns: number): Promise<void> {
  await sendJson<{ columns: number }>('/api/notes_columns', { columns });
}

/** The notes refresh interval in minutes (the route speaks seconds). */
export const MIN_NOTES_MINUTES = 1;
export async function fetchPollMinutes(): Promise<number> {
  return Math.round((await request<{ seconds: number }>('/api/poll_interval')).seconds / 60);
}

export async function savePollMinutes(minutes: number): Promise<void> {
  await sendJson<{ seconds: number }>('/api/poll_interval', { seconds: minutes * 60 });
}
