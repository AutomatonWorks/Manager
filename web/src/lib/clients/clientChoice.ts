/* Which PC the Clients section shows, and what the picker says about the others. No DOM here. */

import type { ClientInfo } from '../api';
import { statePill } from './clients';

/** The PC picked in this browser, else the one already on screen, else one that is online. A PC that goes offline stays
    on screen, and a picked one that comes back after a manager restart takes its place again. */
export function chosenClient(clients: ClientInfo[], saved: string | null, pinned: string | null): ClientInfo | undefined {
  const byId = (id: string | null): ClientInfo | undefined => clients.find((client) => client.clientId === id);
  return byId(saved) ?? byId(pinned) ?? clients.find((client) => client.online) ?? clients[0];
}

/** Tells one failed run from another, '' when the last run needs no mark: a run the user stopped did not fail. */
export function failureKey(client: ClientInfo): string {
  const run = client.run;
  if ((run === null) || (run.state !== 'idle') || (run.outcome === undefined) || (run.outcome === 'completed') || (run.haltedBy === 'user')) {
    return '';
  }
  return `${run.endedAt ?? ''}|${run.reason ?? ''}`;
}

export function unseenFailure(client: ClientInfo, seen: Record<string, string>): boolean {
  const key = failureKey(client);
  return (key !== '') && (seen[client.clientId] !== key);
}

/** One PC's line in the picker. */
export function pickerStatus(client: ClientInfo, seen: Record<string, string>, nowSeconds: number): { cls: string; text: string } {
  const run = client.run;
  if (run?.state === 'running') {
    const status = run.waitingForUser ? 'Waiting for user' : 'running';
    return { cls: 'running', text: run.total > 1 ? `${status}, step ${run.step}/${run.total}` : status };
  }
  return unseenFailure(client, seen) ? { cls: 'failed', text: 'failed' } : statePill(client, nowSeconds);
}
