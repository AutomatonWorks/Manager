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

/** What one PC is doing now, for its line in the picker. A failed run is told apart from it, by unseenFailure. */
export function pickerStatus(client: ClientInfo, nowSeconds: number): { cls: string; text: string } {
  const run = client.run;
  if (run?.state === 'running') {
    const several = run.total > 1;
    if (run.waitingForUser) {
      return { cls: 'running', text: several ? `Waiting for user, step ${run.step}/${run.total}` : 'Waiting for user' };
    }
    return { cls: 'running', text: several ? `Running ${run.step}/${run.total}` : 'Running' };
  }
  const pill = statePill(client, nowSeconds);
  return { cls: pill.cls, text: pill.text.charAt(0).toUpperCase() + pill.text.slice(1) };
}
