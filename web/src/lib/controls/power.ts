/* The power menu's flow: ask, send, then watch the PC go down (or, for a restart, go down and come back) in a dialog
   that stays, the way Wake PC does. The words and the decisions are in powerText.ts. */

import { errorText, sendCommand, type ClientInfo } from '../api';
import { alertUpdate, askConfirm, dialog, openAlert } from '../dialogs/dialogs.svelte';
import { refreshAll } from '../dashboard/live.svelte';
import {
  confirmQuestion,
  elapsedTiming,
  failureText,
  giveUpMs,
  interruptQuestion,
  powerWaiting,
  powerWorking,
  watchStep,
  type PowerAction,
  type WatchPhase,
} from './powerText';
import { elapsed, pause, stateOf, tellNoAnswer } from './wake';

const POLL_MS = 2000;

// one power action at a time owns the dialog; a later one takes it over
let run = 0;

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
      if (tookMs > giveUpMs(action)) {
        tellNoAnswer(name, elapsed(tookMs));
        return;
      }
      continue;
    }
    const step = watchStep(action, phase, state, name, tookMs, elapsed(tookMs));
    phase = step.phase;
    alertUpdate(step.title, step.desc, step.finished ? false : undefined, step.timing);
    if (step.finished) {
      void refreshAll();
      return;
    }
  }
}

async function powerAndWatch(client: ClientInfo, name: string, action: PowerAction): Promise<void> {
  const mine = ++run;
  const shown = openAlert(powerWorking(action, name), powerWaiting(action), true, elapsedTiming(elapsed(0)));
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
  const first = confirmQuestion(action, client, name);
  if (!(await askConfirm(first.title, first.desc, first.okLabel, 'Cancel', false, first.notice))) {
    return;
  }
  const second = interruptQuestion(action, client, name);
  if ((second !== null) && !(await askConfirm(second.title, second.desc, second.okLabel, 'Cancel', true))) {
    return;
  }
  await powerAndWatch(client, name, action);
}
