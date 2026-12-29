/* "Game not running" on a pull history export: its Launch button logs into the game on its PC, on the account picked. */

import type { AutomatonEntry, ClientInfo } from '../api';
import { calendar } from '../calendar/calendar.svelte';
import { showMessage } from '../dialogs/dialogs.svelte';
import { ALL_ACCOUNTS, effectiveAccount } from '../notes/noteAccounts';
import { notes } from '../notes/notes.svelte';
import { dispatchRun } from '../runs/commands/runCommand';
import type { AccountList } from '../settings/settingsSession';
import { LOG_IN_MODE, gameLauncher } from './gachaClients';
import { preselectedAccount } from './launchAccount';

export const LAUNCH_TITLE = 'Game not running';

export interface LaunchRequest {
  clientId: string;
  launcher: AutomatonEntry;
  game: string;
  message: string;
}

/** The "Game not running" dialog; null while it does not show. */
export const launchDialog = $state<{ current: LaunchRequest | null }>({ current: null });

export async function offerLaunch(client: ClientInfo, game: string, label: string): Promise<void> {
  const message = `${label} is not running.`;
  const launcher = gameLauncher(client, game);
  if (launcher === null) {
    await showMessage(LAUNCH_TITLE, message);
    return;
  }
  launchDialog.current = { clientId: client.clientId, launcher, game, message };
}

/** Whether the automaton can be told which account to log into. */
export function takesAccount(launcher: AutomatonEntry): boolean {
  return launcher.manifest?.accountModes?.includes(LOG_IN_MODE) ?? false;
}

/** The account picked until the user picks another. */
export function launchDefault(list: AccountList, game: string): string {
  const cards = notes.payload?.cards ?? [];
  // the filter only applies while Game notes offers it
  const filter = (calendar.payload?.multiAccount === true) ? effectiveAccount(cards, notes.account) : ALL_ACCOUNTS;
  return preselectedAccount(list, cards, filter, game);
}

/** Without an account the game goes on with its own saved session. */
export async function launchGame({ clientId, launcher }: LaunchRequest, account?: string): Promise<void> {
  const step = { automaton: launcher.id, mode: LOG_IN_MODE, onFinish: 'none' };
  await dispatchRun(clientId, [(account === undefined) ? step : { ...step, account }]);
}
