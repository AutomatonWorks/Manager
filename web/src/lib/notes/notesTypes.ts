/* The notes routes' shapes (Ultra's manager/routes/notes.py and api/hoyo/notes.py format_payload). The server keeps
   Ultra's snake_case names; notesApi.ts converts the few multi-word ones to camelCase. */

export type NoteLevel = 'normal' | 'done' | 'warn' | 'urgent' | 'error';

export interface NoteLineData {
  text: string;
  level: string;
}

/** One HoYoLAB account's notes for one game. */
export interface NoteCard {
  /** "game:uid" */
  key: string;
  game: string;
  label: string;
  /** an opaque, stable id of the HoYoLAB account */
  account: string;
  accountName: string;
  header: string;
  /** set when the card's fetch failed and there is no cached copy */
  error: string | null;
  lines: NoteLineData[];
  /** "Tue 14:30": the cached copy's own fetch time, when the live fetch failed */
  stale?: string;
}

export interface NotesPayload {
  cards: NoteCard[];
  /** HoYoLAB accounts logged in */
  accounts: number;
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

/** A row of Manage > Games & accounts: one (account, game) pair the client allows. */
export interface CardChoice {
  key: string;
  account: string;
  accountName: string;
  /** the in-game nickname, null until known */
  nickname: string | null;
  level: number | null;
  uid: string;
  shown: boolean;
  /** its tracker alerts and event reminders are pushed */
  notify: boolean;
}

export interface CardChoiceGame {
  key: string;
  label: string;
  cards: CardChoice[];
}

/** Manage > Games & accounts: each game's cards, and every card key in the order the notes show them. */
export interface CardChoices {
  games: CardChoiceGame[];
  order: string[];
}

/** A switch left out keeps its saved value. */
export interface CardChange {
  key: string;
  shown?: boolean;
  notify?: boolean;
}

export interface HiddenLineChange {
  game: string;
  label: string;
  hidden: boolean;
}
