/* The notes routes' shapes (Ultra's manager/routes/notes.py and api/hoyo/notes.py format_payload). The server keeps
   Ultra's snake_case names; notesApi.ts converts the few multi-word ones to camelCase. */

export type NoteLevel = 'normal' | 'done' | 'warn' | 'urgent' | 'error';

export interface NoteLineData {
  text: string;
  level: string;
}

export interface NoteGame {
  key: string;
  label: string;
  header: string;
  /** set when the game's fetch failed and there is no cached copy */
  error: string | null;
  lines: NoteLineData[];
  /** "Tue 14:30": the cached copy's own fetch time, when the live fetch failed */
  stale?: string;
}

export interface NotesPayload {
  games: NoteGame[];
  /** HoYoLAB accounts logged in */
  accounts: number;
  missing: string[];
  updated: number | null;
  /** how old the manager's snapshot is */
  ageSeconds: number | null;
  lastError: string | null;
}

export interface HiddenLines {
  /** every known line label per game, from the unfiltered cache */
  labels: Record<string, string[]>;
  hidden: Record<string, string[]>;
  gameLabels: Record<string, string>;
}

export interface HiddenLineChange {
  game: string;
  label: string;
  hidden: boolean;
}
