/* Reads every automaton's accounts as soon as the dashboard knows its PC, so no picker waits for them, and again when
   the PC reconnects or a run of that automaton ends (the run may have switched account). */

import type { AutomatonEntry, ClientInfo } from '../api';
import { cachedAccounts, forgetAccounts } from './automatonCache';

interface Seen {
  connectedAt: number | null;
  /** the automatons whose accounts were asked for since the PC connected */
  asked: Set<string>;
  /** the automatons the current run has been on */
  ran: Set<string>;
}

const seen = new Map<string, Seen>();

function seenClient(client: ClientInfo): Seen {
  const known = seen.get(client.clientId);
  if ((known !== undefined) && (known.connectedAt === client.connectedAt)) {
    return known;
  }
  if (known !== undefined) {
    for (const automaton of known.asked) {
      forgetAccounts(client.clientId, automaton);
    }
  }
  const fresh: Seen = { connectedAt: client.connectedAt, asked: new Set(), ran: new Set() };
  seen.set(client.clientId, fresh);
  return fresh;
}

function preload(client: ClientInfo, entry: AutomatonEntry, state: Seen, running: boolean): void {
  if (!entry.manifest?.remoteOps.includes('accounts')) {
    return;
  }
  // a closed automaton answers through a short run of its exe, which the PC could take for the run's own
  if (running && (entry.status.state === 'closed')) {
    return;
  }
  if (!running && state.ran.delete(entry.id)) {
    forgetAccounts(client.clientId, entry.id);
    state.asked.delete(entry.id);
  }
  if (state.asked.has(entry.id)) {
    return;
  }
  state.asked.add(entry.id);
  // a failure is not retried on every poll: whatever needs the accounts asks again and says why it failed
  void cachedAccounts(client.clientId, entry.id).catch(() => undefined);
}

/** Called with every poll's clients; asks only for what is missing. */
export function preloadAccounts(clients: ClientInfo[]): void {
  for (const client of clients.filter((candidate) => candidate.online)) {
    const state = seenClient(client);
    const running = client.run?.state === 'running';
    if (client.run?.state === 'running') {
      state.ran.add(client.run.automaton);
    }
    for (const entry of client.automatons) {
      preload(client, entry, state, running);
    }
  }
}

/** For the tests. */
export function forgetPreloaded(): void {
  seen.clear();
}
