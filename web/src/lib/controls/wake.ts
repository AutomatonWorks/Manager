/* Wake PC (Ultra's clients/wake.js): send the packet, then watch the machine come back in a dialog that stays:
   the packet going out says nothing about whether the PC wakes. */

import { errorText, fetchClients, request, type ClientInfo } from '../api';
import { alertUpdate, dialog, openAlert } from '../dialogs/dialogs.svelte';
import { refreshAll } from '../dashboard/live.svelte';
import { elapsedTiming } from './powerText';
import { WAITING_FOR_PC, WAKE_GIVE_UP_MS, wakeFailed, wakeStep, wakeWorking } from './wakeText';

const POLL_MS = 2000;
const SECONDS_PER_MINUTE = 60;

/** "02m 05s" */
export function elapsed(ms: number): string {
  const seconds = Math.round(ms / 1000);
  const minutes = String(Math.floor(seconds / SECONDS_PER_MINUTE)).padStart(2, '0');
  return `${minutes}m ${String(seconds % SECONDS_PER_MINUTE).padStart(2, '0')}s`;
}

/** The wait is over and the manager could not be asked: the PC may be on or off. */
export function tellNoAnswer(name: string, took: string): void {
  alertUpdate(`Couldn't check ${name}`, `The manager isn't answering after ${took}. Check the PC.`, false);
}

// one wake at a time owns the dialog; a later one takes it over
let run = 0;

export function pause(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function stateOf(clientId: string): Promise<Partial<ClientInfo> | null> {
  try {
    return (await fetchClients()).find((client) => client.clientId === clientId) ?? {};
  } catch {
    // a blip: keep waiting
    return null;
  }
}

export async function wakeAndWatch(clientId: string, name: string): Promise<void> {
  const mine = ++run;
  const started = Date.now();
  const shown = openAlert(wakeWorking(name), WAITING_FOR_PC, true, elapsedTiming(elapsed(0)));
  let mac: string;
  try {
    mac = (await request<{ mac: string }>(`/api/clients/${encodeURIComponent(clientId)}/wake`, { method: 'POST' })).mac;
  } catch (error) {
    if (mine === run) {
      alertUpdate(wakeFailed(name), errorText(error), false);
    }
    return;
  }
  // the dialog is shared: if something else took it over, or the user closed it, this run has nothing left to say
  const owns = (): boolean => (mine === run) && (dialog.current === shown);
  while (owns()) {
    await pause(POLL_MS);
    const state = owns() ? await stateOf(clientId) : null;
    const took = Date.now() - started;
    if (!owns()) {
      return;
    }
    if (state === null) {
      if (took > WAKE_GIVE_UP_MS) {
        tellNoAnswer(name, elapsed(took));
        return;
      }
      continue;
    }
    const step = wakeStep(state, name, mac, took, elapsed(took));
    alertUpdate(step.title, step.desc, step.finished ? false : undefined, step.timing, step.targetMac);
    if (state.online === true) {
      void refreshAll();
    }
    if (step.finished) {
      return;
    }
  }
}
