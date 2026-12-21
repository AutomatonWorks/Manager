/* The routes of the calendar's source switches, filter rules and links (server/routes/CalendarFilters.py). Every
   failure throws an ApiError with the server's reason. */

import { request } from '../../api';
import type { FilterRule, GameKey, SourceName, SourceReport } from '../calendarTypes';

function send<T>(path: string, method: string, body: unknown): Promise<T> {
  return request<T>(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}

export async function fetchSources(): Promise<SourceReport> {
  return (await request<{ sources: SourceReport }>('/api/calendar/sources')).sources;
}

/** One switch per source, for every game. */
export async function setSource(source: SourceName, enabled: boolean): Promise<SourceReport> {
  const path = `/api/calendar/sources/${encodeURIComponent(source)}`;
  return (await send<{ sources: SourceReport }>(path, 'PUT', { enabled })).sources;
}

/** Deletes one game's Ennead and AutomatonWorks API items (never the user's) and fetches both again. */
export async function clearGameSources(game: GameKey): Promise<{ removed: number; sources: SourceReport }> {
  return send<{ removed: number; sources: SourceReport }>('/api/calendar/sources/clear', 'POST', { game });
}

export async function fetchRules(): Promise<FilterRule[]> {
  return (await request<{ rules: FilterRule[] }>('/api/calendar/rules')).rules;
}

/** id chosen here, so a retried create does not add a second rule. */
export async function createRule(rule: FilterRule): Promise<FilterRule> {
  return (await send<{ rule: FilterRule }>('/api/calendar/rules', 'POST', rule)).rule;
}

export async function updateRule(rule: FilterRule): Promise<FilterRule> {
  return (await send<{ rule: FilterRule }>(`/api/calendar/rules/${encodeURIComponent(rule.id)}`, 'PUT', rule)).rule;
}

export async function deleteRule(id: string): Promise<void> {
  await request<{ ok: boolean }>(`/api/calendar/rules/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export async function linkItems(key: string, otherKey: string): Promise<void> {
  await send<{ linked: boolean }>('/api/calendar/links', 'POST', { key, otherKey });
}

export async function unlinkItem(key: string): Promise<void> {
  await send<{ ok: boolean }>('/api/calendar/links', 'DELETE', { key });
}
