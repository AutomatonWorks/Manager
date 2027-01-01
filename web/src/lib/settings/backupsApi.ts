/* Settings > General > Backup (server/routes/Backups.py) and the calendar refresh interval: the routes, and the text
   the tab and the restore / clear dialogs show. */

import { request, sendJson } from '../api';
import { LOCALE } from '../calendar/rows/calendarRows';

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

/** [key, label]: the sections of a bundle in the order a restore applies them. */
export const SECTIONS: [string, string][] = [
  ['calendar', 'Calendar (reminders, edited events)'],
  ['calendarFilters', 'Calendar sources, filter rules and links'],
  ['links', 'Header links'],
  ['thresholds', 'Alert thresholds'],
  ['games', 'Games (order, enabled)'],
  ['notes', 'Hidden trackers'],
  ['prefs', 'Refresh intervals and run timeouts'],
  ['schedules', 'Schedules'],
  ['queuePresets', 'Queue presets'],
];
export const SECTION_KEYS = SECTIONS.map(([key]) => key);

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


export function sectionLabel(key: string): string {
  return SECTIONS.find(([section]) => section === key)?.[1] ?? key;
}

// Clear applies a fresh install's defaults. "set" counts replacements, not deletions.
const CLEAR_ACTIONS: Record<string, string> = {
  calendarFilters: 'Reset sources, remove rules and links',
  links: 'Remove all links',
  thresholds: 'Reset to defaults',
  games: 'Reset order and visibility',
  notes: 'Reset trackers, notifications and layout',
  prefs: 'Reset to defaults',
  schedules: 'Remove all schedules',
  queuePresets: 'Remove all presets',
};

function quantity(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? '' : 's'}`;
}

export function sectionSummary(key: string, counts: Record<string, number>, clear: boolean): string {
  if (key === 'calendar') {
    const changes = `${counts.removed} removed, ${counts.reset} reset`;
    return clear ? changes : `${counts.set} restored, ${changes}`;
  }
  if (clear) {
    return CLEAR_ACTIONS[key] ?? 'Reset to defaults';
  }
  switch (key) {
    case 'calendarFilters':
      return `${quantity(counts.off, 'source')} off, ${quantity(counts.rules, 'rule')}, ${quantity(counts.links, 'link')}`;
    case 'notes':
      return `${quantity(counts.set, 'game')}, ${quantity(counts.cards, 'card')}`;
    case 'links': return quantity(counts.set, 'link');
    case 'thresholds': return quantity(counts.set, 'threshold');
    case 'games': return quantity(counts.set, 'game');
    case 'prefs': return quantity(counts.set, 'setting');
    case 'schedules': return quantity(counts.set, 'schedule');
    case 'queuePresets': return quantity(counts.set, 'preset');
    default: return Object.entries(counts).map(([name, count]) => `${count} ${name}`).join(', ');
  }
}

/** "03 Dec 2026 14:05:09": seconds included, or two manual backups in the same minute look identical. */
export function backupWhen(at: number): string {
  const date = new Date(at * 1000);
  const day = date.toLocaleDateString(LOCALE, { day: '2-digit', month: 'short', year: 'numeric' });
  const time = date.toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  return `${day} ${time}`;
}

export function backupSize(bytes: number): string {
  return (bytes < 1024) ? `${bytes} B` : `${(bytes / 1024).toFixed(1)} KB`;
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
