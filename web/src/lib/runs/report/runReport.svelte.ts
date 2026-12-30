/* Which client's run report is open. */

export const runReport = $state<{ clientId: string | null }>({ clientId: null });

export function openRunReport(clientId: string): void {
  runReport.clientId = clientId;
}

export function closeRunReport(): void {
  runReport.clientId = null;
}
