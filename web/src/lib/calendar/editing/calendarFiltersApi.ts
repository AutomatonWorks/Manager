/* The routes of the calendar's source switches, filter rules and links (server/routes/CalendarFilters.py). Every
   failure throws an ApiError with the server's reason. */

import { request, sendJson } from '../../api';
import type { FilterRule, GameKey, SourceName, SourceReport } from '../calendarTypes';

export async function fetchSources(): Promise<SourceReport> {
  return (await request<{ sources: SourceReport }>('/api/calendar/sources')).sources;
}

/** One switch per source, for every game. */
export async function setSource(source: SourceName, enabled: boolean): Promise<SourceReport> {
  const path = `/api/calendar/sources/${encodeURIComponent(source)}`;
  return (await sendJson<{ sources: SourceReport }>(path, 'PUT', { enabled })).sources;
}

/** Deletes one game's Ennead and AutomatonWorks API items (never the user's) and fetches both again. */
export async function clearGameSources(game: GameKey): Promise<{ removed: number; sources: SourceReport }> {
  return sendJson<{ removed: number; sources: SourceReport }>('/api/calendar/sources/clear', 'POST', { game });
}

export async function fetchRules(): Promise<FilterRule[]> {
  return (await request<{ rules: FilterRule[] }>('/api/calendar/rules')).rules;
}

/** id chosen here, so a retried create does not add a second rule. */
export async function createRule(rule: FilterRule): Promise<FilterRule> {
  return (await sendJson<{ rule: FilterRule }>('/api/calendar/rules', 'POST', rule)).rule;
}

export async function updateRule(rule: FilterRule): Promise<FilterRule> {
  return (await sendJson<{ rule: FilterRule }>(`/api/calendar/rules/${encodeURIComponent(rule.id)}`, 'PUT', rule)).rule;
}

export async function deleteRule(id: string): Promise<void> {
  await request<{ ok: boolean }>(`/api/calendar/rules/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export async function linkItems(key: string, otherKey: string): Promise<void> {
  await sendJson<{ linked: boolean }>('/api/calendar/links', 'POST', { key, otherKey });
}

export async function unlinkItem(key: string): Promise<void> {
  await sendJson<{ ok: boolean }>('/api/calendar/links', 'DELETE', { key });
}
