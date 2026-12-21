/* Which client's run log is open (Ultra's clients/log.js). Pulled on demand, never streamed: the client keeps the
   run's lines in memory and answers a get_log command with them, so nothing is relayed or stored while nobody is
   looking. */

export interface LogTarget {
  clientId: string;
  label: string;
}

export const runLog = $state<{ current: LogTarget | null }>({ current: null });

export function openLogModal(clientId: string, label: string): void {
  runLog.current = { clientId, label };
}

export function closeLogModal(): void {
  runLog.current = null;
}
