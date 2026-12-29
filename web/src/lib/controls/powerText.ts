/* The words and the decisions of the power menu (Sleep, Hibernate, Shut down, Restart), kept apart from the dialogs so
   they can be tested without a browser. power.ts does the asking, the sending and the polling. */

import type { ClientInfo, CommandResult } from '../api';

export type PowerAction = 'sleep' | 'hibernate' | 'shutdown' | 'restart';

const KNOWN_ACTIONS: readonly string[] = ['sleep', 'hibernate', 'shutdown', 'restart'];

const MINUTE_MS = 60 * 1000;
// Going down is quick; a restart also has to boot, log in and let the client autostart
const GIVE_UP_DOWN_MS = 3 * MINUTE_MS;
const GIVE_UP_RESTART_MS = 5 * MINUTE_MS;

interface PowerWords {
  label: string;
  /** after "Couldn't" */
  verb: string;
  /** the title of the status dialog while it happens */
  working: (name: string) => string;
  /** after "Waiting for NAME" */
  waiting: string;
  /** the title once it is done */
  done: (name: string) => string;
  /** after "NAME hasn't" */
  hasnt: string;
  /** after NAME, with the time taken */
  didIn: string;
  /** the confirmation question */
  question: string;
  /** starts the sentence "... now stops it mid-step." */
  stopsIt: string;
}

const WORDS: Record<PowerAction, PowerWords> = {
  sleep: {
    label: 'Sleep',
    verb: 'sleep',
    working: (name) => `Putting ${name} to sleep`,
    waiting: 'to go to sleep',
    done: (name) => `${name} is asleep`,
    hasnt: 'gone to sleep',
    didIn: 'went to sleep in',
    question: 'Do you really want to enter sleep mode?',
    stopsIt: 'Going to sleep',
  },
  hibernate: {
    label: 'Hibernate',
    verb: 'hibernate',
    working: (name) => `Hibernating ${name}`,
    waiting: 'to hibernate',
    done: (name) => `${name} is hibernating`,
    hasnt: 'hibernated',
    didIn: 'hibernated in',
    question: 'Do you really want to enter hibernation mode?',
    stopsIt: 'Hibernating',
  },
  shutdown: {
    label: 'Shut down',
    verb: 'shut down',
    working: (name) => `Shutting down ${name}`,
    waiting: 'to shut down',
    done: (name) => `${name} is off`,
    hasnt: 'shut down',
    didIn: 'shut down in',
    question: 'Do you really want to shut down the computer?',
    stopsIt: 'Shutting down',
  },
  restart: {
    label: 'Restart',
    verb: 'restart',
    working: (name) => `Restarting ${name}`,
    waiting: 'to restart',
    done: (name) => `${name} is back`,
    hasnt: 'restarted',
    didIn: 'restarted in',
    question: 'Do you really want to restart the computer?',
    stopsIt: 'Restarting',
  },
};

export function isPowerAction(value: string): value is PowerAction {
  return KNOWN_ACTIONS.includes(value);
}

/** What the PC's own list offers, in its order; nothing while it is offline. */
export function powerActionsOf(client: ClientInfo): PowerAction[] {
  if (!client.online) {
    return [];
  }
  return (client.power ?? []).filter(isPowerAction);
}

export function powerLabel(action: PowerAction): string {
  return WORDS[action].label;
}

export function powerWorking(action: PowerAction, name: string): string {
  return WORDS[action].working(name);
}

export interface PowerQuestion {
  title: string;
  desc: string;
  okLabel: string;
}

export function confirmQuestion(action: PowerAction, name: string): PowerQuestion {
  const words = WORDS[action];
  return { title: `${words.label} ${name}?`, desc: words.question, okLabel: words.label };
}

/** The second question, only while a run is going: null for an idle PC. */
export function interruptQuestion(action: PowerAction, client: ClientInfo, name: string): PowerQuestion | null {
  const run = client.run;
  if ((run === null) || (run.state !== 'running')) {
    return null;
  }
  const step = (run.step > 0) && (run.total > 1) ? ` (step ${run.step} of ${run.total})` : '';
  return {
    title: 'Interrupt the run?',
    desc: `${name} is running ${run.automaton}${step}.\n${WORDS[action].stopsIt} now stops it mid-step.`,
    okLabel: `${WORDS[action].label} anyway`,
  };
}

export function failureText(action: PowerAction, name: string, result: CommandResult): { title: string; desc: string } {
  return { title: `Couldn't ${WORDS[action].verb} ${name}`, desc: result.detail || 'The PC did not accept it.' };
}

/** going-down: the PC is still reachable; coming-back (a restart only): it went away and has to return. */
export type WatchPhase = 'going-down' | 'coming-back';

export interface WatchStep {
  phase: WatchPhase;
  finished: boolean;
  /** null leaves the dialog's title as it is */
  title: string | null;
  desc: string;
}

/** How long the PC gets to do it before the dialog stops waiting. */
export function giveUpMs(action: PowerAction): number {
  return action === 'restart' ? GIVE_UP_RESTART_MS : GIVE_UP_DOWN_MS;
}

function gaveUp(action: PowerAction, name: string, took: string): WatchStep {
  if (action === 'restart') {
    return { phase: 'coming-back', finished: true, title: 'Still not back', desc: `${name} hasn't come back after ${took}. Check the PC.` };
  }
  return { phase: 'going-down', finished: true, title: 'Still on', desc: `${name} hasn't ${WORDS[action].hasnt} after ${took}. Check the PC.` };
}

/** One poll's decision. `state` is the client's entry (empty when it is gone from the list); `tookMs` and `took` are
    the same time, as a number and as text. */
export function watchStep(
  action: PowerAction,
  phase: WatchPhase,
  state: Partial<ClientInfo>,
  name: string,
  tookMs: number,
  took: string,
): WatchStep {
  const online = state.online === true;
  const words = WORDS[action];
  if (action === 'restart') {
    if ((phase === 'coming-back') && online) {
      return { phase, finished: true, title: words.done(name), desc: `${name} ${words.didIn} ${took}.` };
    }
    const next: WatchPhase = (phase === 'going-down') && !online ? 'coming-back' : phase;
    if (tookMs > giveUpMs(action)) {
      return gaveUp(action, name, took);
    }
    const waiting = (next === 'coming-back') ? `Waiting for ${name} to come back...` : `Waiting for ${name} to restart...`;
    return { phase: next, finished: false, title: null, desc: `${waiting}\n${took}` };
  }
  // reachable while offline means the PC is still on, the client just stopped: not yet asleep or off
  if (!online && (state.hostReachable !== true)) {
    return { phase, finished: true, title: words.done(name), desc: `${name} ${words.didIn} ${took}.` };
  }
  if (tookMs > giveUpMs(action)) {
    return gaveUp(action, name, took);
  }
  return { phase, finished: false, title: null, desc: `Waiting for ${name} ${words.waiting}...\n${took}` };
}
