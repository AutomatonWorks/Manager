/* "Export pull history" on a banner card (Ultra's gacha.js): runs stardb.gg's one-liner on the PC that plays the game
   and hands back the import URL. The browser sends a game key, never a command: the three commands live in the agent
   (agent/GachaExport.py). The run takes tens of seconds, so the agent answers "started" and this polls it, like the
   run log. A failure turns the same "please wait" dialog into one to acknowledge, never a second dialog. */

import { errorText, fetchClients, refusalText, sendCommand, type ClientInfo } from '../api';
import { alertUpdate, closeDialog, dialog, openAlert, showMessage, type DialogRequest } from '../dialogs/dialogs.svelte';
import { snapshotWindow, type WindowSnapshot } from '../motion/windowGrow';
import { exportClient } from './gachaClients';
import { offerLaunch } from './gameLaunch.svelte';

export const GACHA_TERM: Record<string, string> = { genshin: 'wish', zzz: 'signal', hsr: 'warp' };
const POLL_MS = 2000;
const GIVE_UP_MS = 250_000;

export interface GachaState {
  running: boolean;
  ok: boolean | null;
  url: string;
  output: string;
  error: string;
  hint: string;
  recognized: boolean;
}

export interface GachaResult {
  title: string;
  url: string;
  game: string;
  /** the please-wait dialog, which the popup grows out of */
  from: WindowSnapshot | null;
}

/** The result popup with the URL; null while none shows. */
export const gachaResult = $state<{ current: GachaResult | null }>({ current: null });

function capitalised(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function fail(alert: DialogRequest, title: string, message: string): void {
  if (dialog.current === alert) {
    alertUpdate(title, message, false);
  }
}

function report(alert: DialogRequest, state: GachaState, term: string, game: string): void {
  if (state.ok && state.url) {
    let from: WindowSnapshot | null = null;
    if (dialog.current === alert) {
      const waiting = document.querySelector<HTMLElement>('#confirmModal .modal');
      from = (waiting === null) ? null : snapshotWindow(waiting);
      closeDialog(false);
    }
    gachaResult.current = { title: `${capitalised(term)} history`, url: state.url, game, from };
    return;
  }
  const hint = state.hint ? ` ${state.hint}` : '';
  // the raw script output is noise once the failure is a recognised, explained one
  const raw = !state.recognized && state.output ? `\n\n---\n${state.output}` : '';
  fail(alert, `The ${term} export failed`, `${state.error || 'no reason given'}${hint}${raw}`);
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function poll(alert: DialogRequest, client: ClientInfo, term: string, game: string): Promise<void> {
  const host = client.name || client.clientId;
  const deadline = Date.now() + GIVE_UP_MS;
  for (;;) {
    await wait(POLL_MS);
    // closing the dialog stops the watching, not the export on the PC
    if (dialog.current !== alert) {
      return;
    }
    let state: GachaState;
    try {
      state = (await sendCommand(client.clientId, 'gacha_result', {})) as unknown as GachaState;
    } catch (error) {
      fail(alert, 'Lost contact with the client', `${host} stopped answering mid-export.\n\n${errorText(error)}`);
      return;
    }
    if (!state.running) {
      report(alert, state, term, game);
      return;
    }
    if (Date.now() > deadline) {
      fail(alert, 'Still running', `${host} is still working after ${Math.round(GIVE_UP_MS / 1000)}s. `
        + "Check the client's own window; the script may be waiting on it.");
      return;
    }
  }
}

async function startOn(client: ClientInfo, game: string, label: string, term: string): Promise<void> {
  gachaResult.current = null;
  const alert = openAlert(`${label} ${term} history`, `Running ${term} exporter, please wait...`, true);
  try {
    const started = await sendCommand(client.clientId, 'export_gacha', { game });
    if (started.ok === false) {
      fail(alert, "Couldn't start the export", refusalText(started));
      return;
    }
  } catch (error) {
    fail(alert, "Couldn't start the export", errorText(error));
    return;
  }
  await poll(alert, client, term, game);
}

export async function exportGacha(game: string, label: string): Promise<void> {
  const term = GACHA_TERM[game] ?? 'gacha';
  let clients: ClientInfo[];
  try {
    clients = await fetchClients();
  } catch (error) {
    await showMessage("Couldn't reach the manager", errorText(error));
    return;
  }
  const { client, gameOpen } = exportClient(clients, game);
  if (client === null) {
    await showMessage('No client available', `No client online to export ${term} history.`);
    return;
  }
  if (!gameOpen) {
    await offerLaunch(client, game, label);
    return;
  }
  await startOn(client, game, label, term);
}
