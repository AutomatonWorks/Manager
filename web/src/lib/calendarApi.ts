/* The calendar's routes (server/routes/Calendar.py). Every failure throws an ApiError with the server's reason. */

import { request } from './api';
import type {
  CalendarPayload,
  CreatedItem,
  CreateItemBody,
  DeletedItem,
  Discrepancies,
  DoneBody,
  EditedItem,
  EditItemBody,
  GameInfo,
  GameKey,
  Region,
} from './calendarTypes';

function send<T>(path: string, method: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function fetchCalendar(): Promise<CalendarPayload> {
  return request<CalendarPayload>('/api/calendar');
}

/** Fetches every source now, then answers like fetchCalendar. */
export function refreshCalendar(): Promise<CalendarPayload> {
  return request<CalendarPayload>('/api/calendar/refresh', { method: 'POST' });
}

export function createItem(body: CreateItemBody): Promise<CreatedItem> {
  return send<CreatedItem>('/api/calendar/items', 'POST', body);
}

export function editItem(body: EditItemBody): Promise<EditedItem> {
  return send<EditedItem>('/api/calendar/items', 'PUT', body);
}

export function deleteItem(key: string): Promise<DeletedItem> {
  return send<DeletedItem>('/api/calendar/items', 'DELETE', { key });
}

export async function setDone(body: DoneBody): Promise<void> {
  await send<{ ok: boolean }>('/api/calendar/done', 'POST', body);
}

/** until: unix time; null unsnoozes. */
export async function setSnooze(key: string, until: number | null): Promise<void> {
  await send<{ ok: boolean }>('/api/calendar/snooze', 'POST', { key, until });
}

/** days from now; null clears the reminder and its due state. */
export async function setReminder(key: string, days: number | null): Promise<void> {
  await send<{ ok: boolean }>('/api/calendar/reminder', 'PUT', { key, days });
}

/** Puts an edited source item back to what its source says. */
export async function revertItem(key: string): Promise<void> {
  await send<{ ok: boolean }>('/api/calendar/revert', 'POST', { key });
}

export function fetchDiscrepancies(): Promise<Discrepancies> {
  return request<Discrepancies>('/api/calendar/discrepancies');
}

export async function fetchGames(): Promise<GameInfo[]> {
  const body = await request<{ games: GameInfo[] }>('/api/calendar/games');
  return body.games;
}

export async function setRegion(game: GameKey, region: Region): Promise<GameInfo[]> {
  const body = await send<{ games: GameInfo[] }>(`/api/calendar/games/${encodeURIComponent(game)}/region`, 'PUT', {
    region,
  });
  return body.games;
}

/** Every game once, in the new dashboard order, with its enabled flag. */
export async function setGameLayout(games: { key: GameKey; enabled: boolean }[]): Promise<GameInfo[]> {
  const body = await send<{ games: GameInfo[] }>('/api/calendar/games', 'PUT', { games });
  return body.games;
}
