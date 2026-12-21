/* The power menu's flow: ask, send, then watch the PC go down (or, for a restart, go down and come back) in a dialog
   that stays, the way Wake PC does. The words and the decisions are in powerText.ts. */

import { errorText, fetchClients, sendCommand, type ClientInfo } from '../api';
import { alertUpdate, askConfirm, dialog, openAlert } from '../dialogs/dialogs.svelte';
import { refreshAll } from '../dashboard/live.svelte';
import {
  confirmQuestion,
  failureText,
  interruptQuestion,
  powerWorking,
  watchStep,
  type PowerAction,
  type WatchPhase,
} from './powerText';
import { elapsed } from './wake';

const POLL_MS = 2000;

// one power action at a time owns the dialog; a later one takes it over
let run = 0;

function pause(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function stateOf(clientId: string): Promise<Partial<ClientInfo> | null> {
  try {
    return (await fetchClients()).find((client) => client.clientId === clientId) ?? {};
  } catch {
    // a blip: keep waiting
    return null;
  }
}

async function watch(clientId: string, name: string, action: PowerAction, mine: number, shown: object): Promise<void> {
  const started = Date.now();
  let phase: WatchPhase = 'going-down';
  // the dialog is shared: if something else took it over, or the user closed it, this run has nothing left to say
  const owns = (): boolean => (mine === run) && (dialog.current === shown);
  while (owns()) {
    await pause(POLL_MS);
    const state = owns() ? await stateOf(clientId) : null;
    const tookMs = Date.now() - started;
    if (!owns()) {
      return;
    }
    if (state === null) {
      continue;
    }
    const step = watchStep(action, phase, state, name, tookMs, elapsed(tookMs));
    phase = step.phase;
    alertUpdate(step.title, step.desc, step.finished ? false : undefined);
    if (step.finished) {
      void refreshAll();
      return;
    }
  }
}

async function powerAndWatch(client: ClientInfo, name: string, action: PowerAction): Promise<void> {
  const mine = ++run;
  const shown = openAlert(powerWorking(action, name), `Waiting for ${name}...`, true);
  try {
    const result = await sendCommand(client.clientId, 'power', { action });
    if (!result.ok) {
      const failure = failureText(action, name, result);
      if (mine === run) {
        alertUpdate(failure.title, failure.desc, false);
      }
      return;
    }
  } catch (error) {
    if (mine === run) {
      alertUpdate(failureText(action, name, { ok: false }).title, errorText(error), false);
    }
    return;
  }
  await watch(client.clientId, name, action, mine, shown);
}

/** Asks first, twice for a PC that is running something, then sends the order and watches it happen. */
export async function askPower(client: ClientInfo, action: PowerAction): Promise<void> {
  const name = client.name || client.clientId;
  const first = confirmQuestion(action, name);
  if (!(await askConfirm(first.title, first.desc, first.okLabel))) {
    return;
  }
  const second = interruptQuestion(action, client, name);
  if ((second !== null) && !(await askConfirm(second.title, second.desc, second.okLabel, 'Cancel', true))) {
    return;
  }
  await powerAndWatch(client, name, action);
}
