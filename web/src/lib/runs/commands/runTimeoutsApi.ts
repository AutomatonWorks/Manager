/* Settings > General's run timeouts (server/routes/RunTimeouts.py): how long a step may take and how long its log may
   stay quiet, sent by the manager with every run. The server keeps seconds; the page shows and takes whole minutes. */

import { request } from '../../api';

const SECONDS_PER_MINUTE = 60;
// the server's cap, 86400 s
const MAX_MINUTES = 1440;

export interface RunTimeouts {
  launchTimeout: number;
  stallTimeout: number;
}

export interface RunTimeoutMinutes {
  launchMinutes: number;
  stallMinutes: number;
}

export async function fetchRunTimeouts(): Promise<RunTimeoutMinutes> {
  const seconds = await request<RunTimeouts>('/api/run_timeouts');
  return {
    launchMinutes: Math.round(seconds.launchTimeout / SECONDS_PER_MINUTE),
    stallMinutes: Math.round(seconds.stallTimeout / SECONDS_PER_MINUTE),
  };
}

/** A typed minutes field in seconds; throws with the reason when it is not a whole number in range. */
export function typedMinutesToSeconds(label: string, text: string): number {
  const value = Number(text);
  if ((text.trim() === '') || (!Number.isInteger(value)) || (value < 0) || (value > MAX_MINUTES)) {
    throw new Error(`${label} must be a whole number of minutes from 0 to ${MAX_MINUTES}`);
  }
  return value * SECONDS_PER_MINUTE;
}

export async function saveRunTimeouts(launchMinutes: string, stallMinutes: string): Promise<void> {
  const body: RunTimeouts = {
    launchTimeout: typedMinutesToSeconds('Run time limit', launchMinutes),
    stallTimeout: typedMinutesToSeconds('Stall timeout', stallMinutes),
  };
  await request<RunTimeouts>('/api/run_timeouts', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}
