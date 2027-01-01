/* The words and the decisions of Wake PC, kept apart from the dialogs so they can be tested without a browser. wake.ts
   does the sending and the polling. */

import type { ClientInfo } from '../api';
import type { DialogTiming } from '../dialogs/dialogs.svelte';
import { elapsedTiming } from './powerText';

// Boot, log in, and let the client autostart
export const WAKE_GIVE_UP_MS = 3 * 60 * 1000;

export const WAITING_FOR_PC = 'Waiting for PC';
const WAITING_FOR_CLIENT = 'Waiting for client';

export interface WakeStep {
  finished: boolean;
  /** null leaves the dialog's title as it is */
  title: string | null;
  desc: string;
  timing: DialogTiming;
  /** the address the packet went to, only when it is a suspect */
  targetMac: string | null;
}

export function wakeWorking(name: string): string {
  return `Waking ${name}`;
}

export function wakeFailed(name: string): string {
  return `Couldn't wake ${name}`;
}

/** One poll's decision. `state` is the client's entry (empty when it is gone from the list); `tookMs` and `took` are
    the same time, as a number and as text. */
export function wakeStep(state: Partial<ClientInfo>, name: string, mac: string, tookMs: number, took: string): WakeStep {
  if (state.online === true) {
    return { finished: true, title: `${name} is up`, desc: '', timing: { label: 'Woke in', time: took }, targetMac: null };
  }
  const timing = elapsedTiming(took);
  // reachable but not connected is a real stage: the PC is on, its client just hasn't registered yet
  const pcOn = state.hostReachable === true;
  if (tookMs <= WAKE_GIVE_UP_MS) {
    return { finished: false, title: null, desc: pcOn ? WAITING_FOR_CLIENT : WAITING_FOR_PC, timing, targetMac: null };
  }
  if (pcOn) {
    const desc = `Client not connected.\nCheck that the Manager client is running on ${name}.`;
    return { finished: true, title: `${name} is on`, desc, timing, targetMac: null };
  }
  const desc = 'Check the MAC address and Wake-on-LAN settings.';
  return { finished: true, title: `${name} didn't respond`, desc, timing, targetMac: mac };
}
