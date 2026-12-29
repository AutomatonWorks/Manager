/* Wake PC (Ultra's clients/wake.js): send the packet, then watch the machine come back in a dialog that stays. A
   toast was the wrong shape for this: the packet goes out, the toast fades, and the user is left watching an offline
   card with no idea whether anything is happening. */

import { fetchClients, request, type ClientInfo } from '../api';
import { alertUpdate, dialog, openAlert } from '../dialogs/dialogs.svelte';
import { refreshAll } from '../dashboard/live.svelte';

const POLL_MS = 2000;
// Boot, log in, and let the client autostart. Past this the packet almost certainly did not land (wrong MAC, WoL
// disabled in the BIOS, a switch that drops directed broadcasts), and a spinner that never ends says none of that.
const GIVE_UP_MS = 3 * 60 * 1000;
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
  const shown = openAlert(`Waking ${name}`, `Waiting for ${name} to wake up...`, true);
  let mac: string;
  try {
    mac = (await request<{ mac: string }>(`/api/clients/${encodeURIComponent(clientId)}/wake`, { method: 'POST' })).mac;
  } catch (error) {
    if (mine === run) {
      alertUpdate("Couldn't wake it", error instanceof Error ? error.message : String(error), false);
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
      if (took > GIVE_UP_MS) {
        tellNoAnswer(name, elapsed(took));
        return;
      }
      continue;
    }
    if (state.online === true) {
      alertUpdate(`${name} is up`, `${name} woke in ${elapsed(took)}.`, false);
      void refreshAll();
      return;
    }
    if (took > GIVE_UP_MS) {
      alertUpdate('Still asleep', `${name} hasn't come back after ${elapsed(took)}.\nThe packet went to ${mac}. Check that it is the right adapter and that Wake-on-LAN is enabled in its BIOS.`, false);
      return;
    }
    // reachable but not connected is a real stage: the PC is on and booting, the agent just hasn't registered yet
    alertUpdate(null, state.hostReachable === true ? `${name} is on, waiting for the client...\n${elapsed(took)}`
      : `Waiting for ${name} to wake up...\n${elapsed(took)}`);
  }
}
