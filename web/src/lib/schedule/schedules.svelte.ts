/* The stored schedules as the dashboard holds them (Ultra's schedules.js, the data half): every schedule, refreshed
   on the poll, and the calls that add, change and delete one. */

import { request } from '../api';
import type { Schedule, ScheduleBody } from './scheduleRules';

export const scheduleStore = $state({ list: [] as Schedule[] });

const JSON_HEADERS = { 'Content-Type': 'application/json' };

export function schedulesFor(clientId: string): Schedule[] {
  return scheduleStore.list.filter((schedule) => schedule.clientId === clientId);
}

export async function fetchSchedules(): Promise<Schedule[]> {
  return (await request<{ schedules: Schedule[] }>('/api/schedules')).schedules ?? [];
}

export async function loadSchedules(): Promise<void> {
  scheduleStore.list = await fetchSchedules();
}

export async function addSchedule(body: ScheduleBody): Promise<void> {
  await request('/api/schedules', { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify(body) });
  await loadSchedules();
}

export async function patchSchedule(id: string, body: Partial<Pick<Schedule, 'enabled' | 'at' | 'days' | 'wake'>>): Promise<void> {
  await request(`/api/schedules/${encodeURIComponent(id)}`, { method: 'PATCH', headers: JSON_HEADERS, body: JSON.stringify(body) });
  await loadSchedules();
}

export async function removeSchedule(id: string): Promise<void> {
  await request(`/api/schedules/${encodeURIComponent(id)}`, { method: 'DELETE' });
  await loadSchedules();
}
