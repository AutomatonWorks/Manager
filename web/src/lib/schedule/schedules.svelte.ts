/* The stored schedules as the dashboard holds them (Ultra's schedules.js, the data half): every schedule, refreshed
   on the poll, and the calls that add, change and delete one. */

import { request } from '../api';
import type { Schedule, ScheduleBody } from './scheduleRules';

/** now: the manager's clock at the last read, "YYYY-MM-DDTHH:MM:SS" with no zone: the clock a schedule's "at" is on */
export const scheduleStore = $state({ list: [] as Schedule[], now: '' });

interface SchedulesBody {
  schedules: Schedule[];
  now: string;
}

const JSON_HEADERS = { 'Content-Type': 'application/json' };

export function schedulesFor(clientId: string): Schedule[] {
  return scheduleStore.list.filter((schedule) => schedule.clientId === clientId);
}

export function fetchSchedules(): Promise<SchedulesBody> {
  return request<SchedulesBody>('/api/schedules');
}

export function applySchedules(body: SchedulesBody): void {
  scheduleStore.list = body.schedules ?? [];
  scheduleStore.now = body.now;
}

export async function loadSchedules(): Promise<void> {
  applySchedules(await fetchSchedules());
}

export async function addSchedule(body: ScheduleBody): Promise<void> {
  await request('/api/schedules', { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify(body) });
  // Already saved: reporting a failed refresh would invite a duplicate, and the dashboard poll catches up
  await loadSchedules().catch(() => {});
}

export async function patchSchedule(id: string, body: Partial<Pick<Schedule, 'enabled' | 'at' | 'days' | 'wake'>>): Promise<void> {
  await request(`/api/schedules/${encodeURIComponent(id)}`, { method: 'PATCH', headers: JSON_HEADERS, body: JSON.stringify(body) });
  await loadSchedules();
}

export async function removeSchedule(id: string): Promise<void> {
  await request(`/api/schedules/${encodeURIComponent(id)}`, { method: 'DELETE' });
  await loadSchedules();
}
