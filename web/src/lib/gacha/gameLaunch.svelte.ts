/* "Game not running" on a pull history export: its Launch button logs into the game on its PC, on the account picked. */

import { errorText, fetchClients, type AutomatonEntry, type ClientInfo } from '../api';
import { calendar } from '../calendar/calendar.svelte';
import { withDeadline } from '../deadline';
import { showMessage } from '../dialogs/dialogs.svelte';
import { ALL_ACCOUNTS, effectiveAccount } from '../notes/noteAccounts';
import { notes } from '../notes/notes.svelte';
import { dispatchRun } from '../runs/commands/runCommand';
import type { AccountList } from '../settings/settingsSession';
import { LOG_IN_MODE, gameLauncher } from './gachaClients';
import { preselectedAccount } from './launchAccount';
import { GACHA_TERM, runExport } from './exportJob.svelte';

export const LAUNCH_TITLE = 'Game not running';
const CHECK_MS = 2000;
const CLIENT_TIMEOUT_MS = 10_000;
const LAUNCH_TIMEOUT_MS = 120_000;

export interface LaunchRequest {
  clientId: string;
  launcher: AutomatonEntry;
  game: string;
  label: string;
  history: string;
  host: string;
  phase: 'idle' | 'launching' | 'ready' | 'exporting' | 'missing' | 'offline' | 'failed' | 'closed' | 'timeout' | 'checking';
  detail: string;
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
  const term = game === 'zzz' ? 'Signal Search' : GACHA_TERM[game];
  launchDialog.current = {
    clientId: client.clientId, launcher, game, label, host: client.name || client.clientId,
    history: `${term.charAt(0).toUpperCase()}${term.slice(1)} history`, phase: 'idle', detail: '',
  };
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
export async function launchGame(request: LaunchRequest, account?: string): Promise<void> {
  if ((request.phase !== 'idle') && (request.phase !== 'closed')) {
    return;
  }
  const { clientId, launcher } = request;
  request.phase = 'launching';
  request.detail = '';
  const step = { automaton: launcher.id, mode: LOG_IN_MODE, onFinish: 'none' };
  const steps = [(account === undefined) ? step : { ...step, account }];
  const accepted = await dispatchRun(clientId, steps, '', false, (_title, message) => {
    request.detail = message;
  });
  if (!accepted) {
    request.phase = 'idle';
    return;
  }
  if (launchDialog.current === request) {
    void watchGame(request);
  }
}

/** Never switch to a different PC just because it has the same game open. */
async function gameStatus(request: LaunchRequest): Promise<'open' | 'closed' | 'offline'> {
  const clients = await withDeadline(fetchClients(), CLIENT_TIMEOUT_MS);
  const client = clients.find((item) => item.clientId === request.clientId);
  const entry = client?.automatons.find((item) => item.id === request.launcher.id);
  if (!client?.online || !entry?.game) {
    return 'offline';
  }
  return entry.game.state === 'open' ? 'open' : 'closed';
}

// Each retry or reconnect supersedes any outstanding game check, even if the phase later repeats.
let watchId = 0;

async function watchGame(request: LaunchRequest): Promise<void> {
  const id = ++watchId;
  const deadline = Date.now() + LAUNCH_TIMEOUT_MS;
  const active = () => (launchDialog.current === request) && (id === watchId);
  while (active()) {
    if (request.phase !== 'checking') {
      await new Promise<void>((resolve) => setTimeout(resolve, CHECK_MS));
    }
    if (!active()) {
      return;
    }
    let status;
    try {
      status = await gameStatus(request);
    } catch (error) {
      if (active()) {
        request.phase = 'offline';
        request.detail = errorText(error);
      }
      return;
    }
    if (!active()) {
      return;
    }
    if (status === 'offline') {
      request.detail = '';
      request.phase = 'offline';
      return;
    }
    if (status === 'closed') {
      if (request.phase !== 'launching') {
        request.detail = '';
        request.phase = 'closed';
        return;
      }
      if (Date.now() >= deadline) {
        request.phase = 'timeout';
        return;
      }
    } else if ((request.phase === 'launching') || (request.phase === 'checking')) {
      request.phase = 'ready';
    }
  }
}

export function reconnect(request: LaunchRequest): void {
  request.phase = 'checking';
  request.detail = '';
  void watchGame(request);
}

export async function retryExport(request: LaunchRequest): Promise<void> {
  if (!['ready', 'missing', 'failed'].includes(request.phase)) {
    return;
  }
  watchId++;
  request.phase = 'exporting';
  request.detail = '';
  const active = () => launchDialog.current === request;
  try {
    const status = await gameStatus(request);
    if (!active()) {
      return;
    }
    if (status !== 'open') {
      request.phase = status;
      return;
    }
  } catch (error) {
    request.phase = 'offline';
    request.detail = errorText(error);
    return;
  }
  const failure = await runExport(request.clientId, request.host, request.game, 'launchModal', active);
  if (!active()) {
    return;
  }
  if (!failure) {
    launchDialog.current = null;
    return;
  }
  request.detail = failure.message;
  if (failure.disconnected) {
    request.phase = 'offline';
    return;
  }
  request.phase = failure.missing ? 'missing' : 'failed';
  void watchGame(request);
}
