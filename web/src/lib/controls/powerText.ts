/* The words and the decisions of the power menu (Sleep, Hibernate, Shut down, Restart), kept apart from the dialogs so
   they can be tested without a browser. power.ts does the asking, the sending and the polling. */

import type { ClientInfo, CommandResult } from '../api';
import type { DialogTiming } from '../dialogs/dialogs.svelte';

export type PowerAction = 'sleep' | 'hibernate' | 'shutdown' | 'restart';

const KNOWN_ACTIONS: readonly string[] = ['sleep', 'hibernate', 'shutdown', 'restart'];
const SESSION_KEPT: readonly PowerAction[] = ['sleep', 'hibernate'];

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
  /** the status until the PC goes down */
  waiting: string;
  /** the title once it is done */
  done: (name: string) => string;
  /** after "NAME hasn't" */
  hasnt: string;
  /** beside the time taken */
  didIn: string;
  /** the title of the confirmation */
  question: (name: string) => string;
  /** what happens to what is open on the PC */
  consequence: string;
}

const WORDS: Record<PowerAction, PowerWords> = {
  sleep: {
    label: 'Sleep',
    verb: 'sleep',
    working: (name) => `Putting ${name} to sleep`,
    waiting: 'Waiting for the PC to go to sleep',
    done: (name) => `${name} is asleep`,
    hasnt: 'gone to sleep',
    didIn: 'Went to sleep in',
    question: (name) => `Put ${name} to sleep?`,
    consequence: 'Open apps will stay in memory.',
  },
  hibernate: {
    label: 'Hibernate',
    verb: 'hibernate',
    working: (name) => `Hibernating ${name}`,
    waiting: 'Waiting for the PC to hibernate',
    done: (name) => `${name} is hibernating`,
    hasnt: 'hibernated',
    didIn: 'Hibernated in',
    question: (name) => `Hibernate ${name}?`,
    consequence: 'Your session will be saved to disk.',
  },
  shutdown: {
    label: 'Shut down',
    verb: 'shut down',
    working: (name) => `Shutting down ${name}`,
    waiting: 'Waiting for the PC to shut down',
    done: (name) => `${name} is off`,
    hasnt: 'shut down',
    didIn: 'Shut down in',
    question: (name) => `Shut down ${name}?`,
    consequence: 'Open apps will close. Save your work first.',
  },
  restart: {
    label: 'Restart',
    verb: 'restart',
    working: (name) => `Restarting ${name}`,
    waiting: 'Waiting for the PC to restart',
    done: (name) => `${name} is back`,
    hasnt: 'restarted',
    didIn: 'Restarted in',
    question: (name) => `Restart ${name}?`,
    consequence: 'Open apps will close. Save your work first.',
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

/** The menu's groups, without the empty ones: what keeps the session, then what ends it. */
export function powerGroupsOf(client: ClientInfo): PowerAction[][] {
  const actions = powerActionsOf(client);
  const keeping = actions.filter((action) => SESSION_KEPT.includes(action));
  const ending = actions.filter((action) => !SESSION_KEPT.includes(action));
  return [keeping, ending].filter((group) => group.length > 0);
}

export function powerLabel(action: PowerAction): string {
  return WORDS[action].label;
}

export function powerWorking(action: PowerAction, name: string): string {
  return WORDS[action].working(name);
}

export function powerWaiting(action: PowerAction): string {
  return WORDS[action].waiting;
}

export function elapsedTiming(took: string): DialogTiming {
  return { label: 'Elapsed', time: took };
}

export interface PowerQuestion {
  title: string;
  desc: string;
  okLabel: string;
}

interface ActiveRun {
  automaton: string;
  /** "step 2 of 4", '' for a run of one step */
  step: string;
}

function activeRun(client: ClientInfo): ActiveRun | null {
  const run = client.run;
  if ((run === null) || (run.state !== 'running')) {
    return null;
  }
  const step = ((run.step > 0) && (run.total > 1)) ? `step ${run.step} of ${run.total}` : '';
  return { automaton: run.automaton, step };
}

/** The first question; `notice` says what is running, null for an idle PC. */
export function confirmQuestion(action: PowerAction, client: ClientInfo, name: string): PowerQuestion & { notice: string | null } {
  const words = WORDS[action];
  const run = activeRun(client);
  const step = run?.step ? ` (${run.step})` : '';
  const notice = (run === null) ? null : `${run.automaton} is running${step}.`;
  return { title: words.question(name), desc: words.consequence, okLabel: words.label, notice };
}

/** The second question, only while a run is going: null for an idle PC. */
export function interruptQuestion(action: PowerAction, client: ClientInfo, name: string): PowerQuestion | null {
  const run = activeRun(client);
  if (run === null) {
    return null;
  }
  const during = run.step ? ` during ${run.step}` : '';
  return {
    title: 'Interrupt the run?',
    desc: `This will interrupt ${run.automaton} on ${name}${during}.`,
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
  /** null when the text already says how long it took */
  timing: DialogTiming | null;
}

/** How long the PC gets to do it before the dialog stops waiting. */
export function giveUpMs(action: PowerAction): number {
  return action === 'restart' ? GIVE_UP_RESTART_MS : GIVE_UP_DOWN_MS;
}

function gaveUp(action: PowerAction, name: string, took: string): WatchStep {
  if (action === 'restart') {
    return { phase: 'coming-back', finished: true, title: 'Still not back', desc: `${name} hasn't come back after ${took}. Check the PC.`, timing: null };
  }
  return { phase: 'going-down', finished: true, title: 'Still on', desc: `${name} hasn't ${WORDS[action].hasnt} after ${took}. Check the PC.`, timing: null };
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
  const done: WatchStep = { phase, finished: true, title: words.done(name), desc: '', timing: { label: words.didIn, time: took } };
  if (action === 'restart') {
    if ((phase === 'coming-back') && online) {
      return done;
    }
    const next: WatchPhase = (phase === 'going-down') && !online ? 'coming-back' : phase;
    if (tookMs > giveUpMs(action)) {
      return gaveUp(action, name, took);
    }
    const waiting = (next === 'coming-back') ? 'Waiting for reconnection' : words.waiting;
    return { phase: next, finished: false, title: null, desc: waiting, timing: elapsedTiming(took) };
  }
  // reachable while offline means the PC is still on, the client just stopped: not yet asleep or off
  if (!online && (state.hostReachable !== true)) {
    return done;
  }
  if (tookMs > giveUpMs(action)) {
    return gaveUp(action, name, took);
  }
  return { phase, finished: false, title: null, desc: words.waiting, timing: elapsedTiming(took) };
}
