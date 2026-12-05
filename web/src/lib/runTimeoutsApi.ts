/* Settings > General's run timeouts (server/routes/RunTimeouts.py): how long a step may take and how long its log may
   stay quiet, sent by the manager with every run. The values go as typed: the server's 422 says what is wrong. */

import { request } from './api';

export interface RunTimeouts {
  launchTimeout: number;
  stallTimeout: number;
}

export function fetchRunTimeouts(): Promise<RunTimeouts> {
  return request<RunTimeouts>('/api/run_timeouts');
}

/** A typed field as a number when it reads as one, else the text itself, so the server refuses it with its reason
    instead of the page quietly turning it into something else. */
export function typedSeconds(text: string): number | string {
  const value = Number(text);
  return (text.trim() !== '') && Number.isFinite(value) ? value : text;
}

export async function saveRunTimeouts(launchTimeout: string, stallTimeout: string): Promise<void> {
  await request<RunTimeouts>('/api/run_timeouts', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ launchTimeout: typedSeconds(launchTimeout), stallTimeout: typedSeconds(stallTimeout) }),
  });
}
