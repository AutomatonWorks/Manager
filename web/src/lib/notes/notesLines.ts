/* The pure side of the notes cards (Ultra's notes.js, ui/noteline.js and games.js sortGames). */

import type { HiddenLineChange, NoteLevel } from './notesTypes';

/** resin and battery tick continuously, so an older reading is silently wrong */
export const STALE_AFTER_SECONDS = 600;

export const MIN_COLUMNS = 1;
export const MAX_COLUMNS = 3;

const LEVELS: readonly string[] = ['normal', 'done', 'warn', 'urgent', 'error'];
const METER_PATTERN = /(\d+)\s*\/\s*(\d+)/;
const AMOUNT_TIME_PATTERN = /^(\d+\s*\/\s*\d+)\s+(\(.*\))$/;
// the manager's done / not done marks (hoyolab/NoteClock.py)
const COMPLETION_WORDS: Record<string, string> = { '\u2705': 'Complete', '\u274c': 'Incomplete' };

export function isStale(ageSeconds: number | null): boolean {
  return (ageSeconds !== null) && (ageSeconds > STALE_AFTER_SECONDS);
}

export function agoLabel(seconds: number | null): string {
  if (seconds === null) {
    return 'never updated';
  }
  if (seconds < 60) {
    return 'updated just now';
  }
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return `updated ${minutes}m ago`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return `updated ${hours}h ago`;
  }
  return `updated ${Math.floor(hours / 24)}d ago`;
}

export function clampColumns(pref: number): number {
  return Math.max(MIN_COLUMNS, Math.min(MAX_COLUMNS, pref));
}

/** The setting is a maximum, not a fixed count: two columns with one game leaves a card at half width next to a
    hole. Never more columns than there are cards. */
export function notesCols(pref: number, cards: number): number {
  return Math.max(1, Math.min(pref, cards || 1));
}

export function chunkRows<T>(items: T[], size: number): T[][] {
  const rows: T[][] = [];
  for (let start = 0; start < items.length; start += size) {
    rows.push(items.slice(start, start + size));
  }
  return rows;
}

export interface ParsedLine {
  level: NoteLevel;
  /** the text before the first ": ", null when the line has none */
  label: string | null;
  value: string;
  /** the "(countdown - time)" after an N/M amount, "" without one */
  detail: string;
  /** 0-100 when the text holds a real N/M pair */
  meterPercent: number | null;
}

/** "Label: 57/240 (...)" is a label, a value and, for a real N/M pair, a meter bar. */
export function parseLine(text: string, level: string): ParsedLine {
  const known = (LEVELS.includes(level) ? level : 'normal') as NoteLevel;
  const split = text.indexOf(': ');
  const label = (split >= 0) ? text.slice(0, split) : null;
  const rest = (split >= 0) ? text.slice(split + 2) : text;
  const timed = AMOUNT_TIME_PATTERN.exec(rest);
  const value = timed?.[1] ?? COMPLETION_WORDS[rest] ?? rest;
  const detail = timed?.[2] ?? '';
  const pair = METER_PATTERN.exec(text);
  let meterPercent: number | null = null;
  if (pair !== null) {
    const current = parseInt(pair[1], 10);
    const max = parseInt(pair[2], 10);
    if ((max > 1) && (current <= max)) {
      meterPercent = Math.round((current / max) * 100);
    }
  }
  return { level: known, label, value, detail, meterPercent };
}

/** The live labels plus the already-hidden ones: a hidden label vanishes from the live list but must stay
    re-enableable. */
export function manageableLabels(live: string[], hidden: string[]): string[] {
  return Array.from(new Set([...live, ...hidden]));
}

/** The pending toggles with `change` in place of any earlier one for the same line. */
export function withToggle(pending: HiddenLineChange[], change: HiddenLineChange): HiddenLineChange[] {
  const others = pending.filter((entry) => !((entry.game === change.game) && (entry.label === change.label)));
  return [...others, change];
}

/** One game's hidden labels with the unsaved toggles applied. */
export function draftHidden(saved: string[], pending: HiddenLineChange[], game: string): string[] {
  const hidden = new Set(saved);
  for (const change of pending) {
    if (change.game !== game) {
      continue;
    }
    if (change.hidden) {
      hidden.add(change.label);
    } else {
      hidden.delete(change.label);
    }
  }
  return [...hidden];
}

/** A copy of `items` in the canonical game order; one whose key is not in it (an unwatched or unknown game)
    sinks to the end instead of disappearing. */
export function sortByOrder<T>(items: T[], order: string[], keyOf: (item: T) => string): T[] {
  const rank = (item: T): number => {
    const index = order.indexOf(keyOf(item));
    return (index === -1) ? Number.MAX_SAFE_INTEGER : index;
  };
  return [...items].sort((a, b) => rank(a) - rank(b));
}
