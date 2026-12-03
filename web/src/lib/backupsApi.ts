/* Settings > General > Backup (server/routes/Backups.py) and the calendar refresh interval: the routes, and the text
   the tab and the restore / clear dialogs show. */

import { request } from './api';
import { LOCALE } from './calendarRows';

export interface StoredBackup {
  name: string;
  /** unix seconds */
  at: number;
  size: number;
  origin: 'auto' | 'manual';
}

export interface BackupSchedule {
  auto: boolean;
  intervalHours: number;
  keep: number;
  /** unix seconds of the last automatic backup; 0 for none */
  last: number;
}

export interface ApplyResult {
  counts: Record<string, Record<string, number>>;
  warnings: string[];
}

/** [key, label, available]: the sections of a bundle in the order a restore applies them. Schedules and hidden note
    lines were in Ultra's bundle and arrive with their features, so the pickers show them disabled. */
export const SECTIONS: [string, string, boolean][] = [
  ['calendar', 'Calendar (reminders, edited events)', true],
  ['links', 'Header links', true],
  ['thresholds', 'Alert thresholds', true],
  ['games', 'Games (order, enabled, region)', true],
  ['prefs', 'Refresh intervals', true],
  ['schedules', 'Schedules', false],
  ['notes', 'Hidden note lines', false],
];
export const AVAILABLE_SECTIONS = SECTIONS.filter(([, , available]) => available).map(([key]) => key);

export const MIN_POLL_HOURS = 1;
export const MAX_POLL_HOURS = 168;
export const MIN_BACKUP_HOURS = 1;
export const MAX_BACKUP_HOURS = 720;
export const MIN_KEEP = 1;
export const MAX_KEEP = 999;

/** A typed number as a whole one inside [min, max]; anything unreadable is `fallback`. */
export function clampWhole(value: string | number, min: number, max: number, fallback: number): number {
  const parsed = Math.round(Number(value));
  if (!Number.isFinite(parsed) || (String(value).trim() === '')) {
    return fallback;
  }
  return Math.min(max, Math.max(min, parsed));
}

/** How far back the kept copies reach (Ultra's coverage line): the two numbers only mean something together. */
export function coverageText(everyHours: number, keep: number): string {
  const hours = everyHours * keep;
  let span: string;
  if (hours < 48) {
    span = `${hours} hours`;
  } else if (((hours % 168) === 0) && (hours >= 168)) {
    span = `${hours / 168} week${(hours === 168) ? '' : 's'}`;
  } else {
    span = `${Math.round(hours / 24)} days`;
  }
  return `${keep} x ${everyHours}h is about ${span} of history.`;
}

export function sectionLabel(key: string): string {
  return SECTIONS.find(([section]) => section === key)?.[1] ?? key;
}

/** The dry run's report, one line per section, then the warnings. */
export function describeCounts(result: ApplyResult): string {
  const lines = Object.entries(result.counts).map(([section, counts]) => {
    const parts = Object.entries(counts).map(([name, count]) => `${name} ${count}`).join(', ');
    return `${sectionLabel(section)}: ${parts}`;
  });
  if (result.warnings.length) {
    lines.push('', 'Warnings:', ...result.warnings);
  }
  return lines.join('\n');
}

/** "03 Dec 14:05:09": seconds included, or two manual backups in the same minute look identical. */
export function backupWhen(at: number): string {
  const date = new Date(at * 1000);
  const day = date.toLocaleDateString(LOCALE, { day: '2-digit', month: 'short' });
  const time = date.toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  return `${day} ${time}`;
}

export function backupSize(bytes: number): string {
  return (bytes < 1024) ? `${bytes} B` : `${(bytes / 1024).toFixed(1)} KB`;
}

function sendJson<T>(path: string, method: string, body: unknown): Promise<T> {
  return request<T>(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}

export async function fetchBackups(): Promise<StoredBackup[]> {
  return (await request<{ backups: StoredBackup[] }>('/api/backups')).backups;
}

export async function backUpNow(): Promise<string> {
  return (await request<{ name: string }>('/api/backups', { method: 'POST' })).name;
}

export function backupPath(name: string): string {
  return `/api/backups/${encodeURIComponent(name)}`;
}

export function readBackup(name: string): Promise<unknown> {
  return request<unknown>(backupPath(name));
}

export function fetchSchedule(): Promise<BackupSchedule> {
  return request<BackupSchedule>('/api/backups/settings');
}

export function saveSchedule(schedule: Omit<BackupSchedule, 'last'>): Promise<BackupSchedule> {
  return sendJson<BackupSchedule>('/api/backups/settings', 'PUT', schedule);
}

export function restoreBackup(bundle: unknown, sections: string[], dryRun: boolean): Promise<ApplyResult> {
  return sendJson<ApplyResult>('/api/backups/restore', 'POST', { bundle, sections, dryRun });
}

export function clearSections(sections: string[], dryRun: boolean): Promise<ApplyResult> {
  return sendJson<ApplyResult>('/api/backups/clear', 'POST', { sections, dryRun });
}

export async function fetchPollHours(): Promise<number> {
  return (await request<{ hours: number }>('/api/calendar/interval')).hours;
}

export async function savePollHours(hours: number): Promise<void> {
  await sendJson<{ hours: number }>('/api/calendar/interval', 'PUT', { hours });
}
