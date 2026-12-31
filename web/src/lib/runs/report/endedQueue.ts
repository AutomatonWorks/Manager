/* Opens the report by itself when a queue this page saw running ends, or a single run the user stopped. The runs seen
   survive a reload of the page: it reloads when the manager comes back, as after a queue that ends in sleep. */

import type { ClientInfo } from '../../api';
import { isDialogOpen } from '../../dialogs/modalStack';
import { fetchRunReport, type RunReport, type RunReportReply } from './runReport';
import { openRunReport, runReport } from './runReport.svelte';

const SEEN_KEY = 'ua_runs_seen';

function savedSeen(): string[] {
  try {
    return (JSON.parse(sessionStorage.getItem(SEEN_KEY) ?? '[]') as string[] | null) ?? [];
  } catch {
    return [];
  }
}

const seen = new Set<string>(savedSeen());

function save(): void {
  try {
    sessionStorage.setItem(SEEN_KEY, JSON.stringify([...seen]));
  } catch {
    // blocked: the runs seen last until the page reloads
  }
}

function markSeen(clients: ClientInfo[]): void {
  for (const client of clients) {
    if ((client.run?.state === 'running') && !seen.has(client.clientId)) {
      seen.add(client.clientId);
      save();
    }
  }
}

/** Stopped by the user, with Stop or the panic button, once it had done something. */
function wasInterrupted(run: ClientInfo['run'], report: RunReport): boolean {
  return (run?.state === 'idle') && (run.outcome === 'halted') && (run.haltedBy === 'user') && (report.entries.length > 0);
}

/** Called on every poll. `shown` is the PC on screen: another one's report waits until it is picked. */
export async function openEndedQueue(clients: ClientInfo[], shown: ClientInfo | undefined): Promise<void> {
  markSeen(clients);
  if ((shown === undefined) || (shown.run?.state === 'running') || !seen.has(shown.clientId)) {
    return;
  }
  const { clientId, run } = shown;
  const isAway = run === null;
  let reply: RunReportReply;
  try {
    reply = await fetchRunReport(clientId);
  } catch {
    // the next poll asks again
    return;
  }
  const report = reply.report;
  const hasEnded = (report !== null) && (report.endedAt !== null);
  const isOnScreen = runReport.clientId === clientId;
  // a PC that dropped off mid-queue may still be running it; an open dialog is not covered
  if ((isAway && !hasEnded) || (isDialogOpen() && !isOnScreen)) {
    return;
  }
  // false when an earlier poll's answer already opened it
  const isPending = seen.delete(clientId);
  save();
  if (isPending && hasEnded && ((report.total > 1) || wasInterrupted(run, report)) && !isOnScreen) {
    openRunReport(clientId);
  }
}
