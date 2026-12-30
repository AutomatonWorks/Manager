/* What a client card says, worked out from the API data alone: the state pill and the options of the run picker
   (the badges are clientBadges.ts, the run facts runFacts.ts). No DOM here, so all of it is testable. */

import type { AutomatonEntry, ClientInfo, MacroDef, Manifest } from '../api';
import type { QueuedPreset, QueueStep } from '../dashboard/dashboardState.svelte';
import { ago } from '../format';
import { isHsr } from '../hsr/hsrPower';

/** Never offered from the dashboard: it opens the automaton's own menu on the PC. */
export const LAUNCH_MENU_KEY = 'launch_menu';
const MODE_PREFIX = 'mode:';
const MACRO_PREFIX = 'macro:';

export function shortAutomaton(id: string): string {
  return id.replace(/-automaton$/i, '');
}

/** The short names, unless two of them would read the same: then every one keeps its full name. */
export function automatonLabels(automatons: AutomatonEntry[]): Map<string, string> {
  const shorts = automatons.map((entry) => shortAutomaton(entry.id));
  const ambiguous = new Set(shorts).size !== shorts.length;
  return new Map(automatons.map((entry, index) => [entry.id, ambiguous ? entry.id : shorts[index]]));
}

export function clientsCount(clients: ClientInfo[]): string {
  if (clients.length === 0) {
    return '';
  }
  const online = clients.filter((client) => client.online).length;
  return `${online}/${clients.length} online`;
}

/** Offline, but its PC answers the manager's ping: on, with the agent not running. */
export function pcOn(client: ClientInfo): boolean {
  return !client.online && (client.hostReachable === true);
}

export function statePill(client: ClientInfo, nowSeconds: number): { cls: string; text: string } {
  if (client.online) {
    return { cls: 'online', text: 'online' };
  }
  if (pcOn(client)) {
    return { cls: 'pc-on', text: 'PC on - client not running' };
  }
  return { cls: 'offline', text: `offline - ${ago(nowSeconds - client.lastSeen)}` };
}

export function versionLine(manifest: Manifest): string {
  return `v${manifest.appVersion} - commons ${manifest.commonsVersion}`;
}

export interface PickerOption {
  value: string;
  label: string;
}

export interface PickerGroup {
  label: string;
  options: PickerOption[];
}

export type StageFlow = 'combat' | 'interactive' | 'preset';

/** Which stage modal a macro opens, or null when it runs without one (or its picker is not one this Manager knows). */
function macroFlow(macro: MacroDef): StageFlow | null {
  return (macro.stagePicker === 'combat') || (macro.stagePicker === 'interactive') ? macro.stagePicker : null;
}

export interface StageTarget {
  flow: StageFlow;
  /** the mode key or the macro id */
  key: string;
  label: string;
  modal: StageModalKind;
}

/** The game whose stage modal opens; 'preset' is the plain picker of an automaton without stage macros. */
export type StageModalKind = 'zzz' | 'hsr' | 'preset';

function modalKind(manifest: Manifest): StageModalKind {
  if (isHsr(manifest)) {
    return 'hsr';
  }
  return manifest.macros.some((macro) => macroFlow(macro) !== null) ? 'zzz' : 'preset';
}

/** What a stage modal resolves for a queued step: the stage in words, and the account settings the agent writes
    right before the step runs. */
export interface PickedStage {
  label: string;
  preset: QueuedPreset;
}

/** A stage modal opened to stage a step instead of running it (Ultra's queue mode): confirming resolves the pick,
    closing resolves null. initial is the queued step being re-pointed, or null for a fresh one. */
export interface StageQueue {
  initial: QueueStep | null;
  resolve: (picked: PickedStage | null) => void;
}

/** How a card opens a stage modal: the run's end action, and the queue variant when it stages instead of running. */
export interface StageOpen {
  launchAccount?: string;
  onFinish: string;
  queue?: StageQueue;
}

/** What the Run button opens for a picker value, or null when the run needs no stage. */
export function stageTarget(manifest: Manifest | undefined, value: string): StageTarget | null {
  if (manifest === undefined) {
    return null;
  }
  const modal = modalKind(manifest);
  if (value.startsWith(MODE_PREFIX)) {
    const mode = manifest.launchModes.find((candidate) => candidate.key === value.slice(MODE_PREFIX.length));
    return (mode !== undefined) && mode.needsStage ? { flow: 'preset', key: mode.key, label: mode.label, modal } : null;
  }
  const macro = manifest.macros.find((candidate) => MACRO_PREFIX + candidate.id === value);
  const flow = macro === undefined ? null : macroFlow(macro);
  return (macro !== undefined) && (flow !== null) ? { flow, key: macro.id, label: macro.label, modal } : null;
}

/** The run picker (Ultra's fillModes): the macros grouped by their menu section while the game is open, the launch
    modes in manifest order while it is closed, since a macro drives a game that is already up. gameOpen null: the
    PC does not know the automaton's game (no game exe in its settings), so both are offered. */
export function runOptions(manifest: Manifest | undefined, gameOpen: boolean | null = null): PickerGroup[] {
  if (manifest === undefined) {
    return [];
  }
  const groups: PickerGroup[] = [];
  const modes = manifest.launchModes
    .filter((mode) => mode.key !== LAUNCH_MENU_KEY)
    .map((mode) => ({ value: MODE_PREFIX + mode.key, label: mode.label }));
  if ((gameOpen !== true) && (modes.length > 0)) {
    groups.push({ label: 'Launch modes', options: modes });
  }
  if (gameOpen === false) {
    return groups;
  }
  const sections = new Map<string, PickerOption[]>();
  for (const macro of manifest.macros) {
    const section = macro.section || 'Macros';
    // a macro that opens its own window on the PC runs remotely only through its stage picker; without one it
    // cannot be started from here at all, so it is not offered (the user's call, 2026-12-06)
    if (macro.needsGui && (macroFlow(macro) === null)) {
      continue;
    }
    const option = { value: MACRO_PREFIX + macro.id, label: macro.label };
    sections.set(section, [...(sections.get(section) ?? []), option]);
  }
  for (const [label, options] of sections) {
    groups.push({ label, options });
  }
  return groups;
}

export function isMacroPick(value: string): boolean {
  return value.startsWith(MACRO_PREFIX);
}

/** The launch mode key of a picker value, or '' for a macro. */
export function modeKey(value: string): string {
  return value.startsWith(MODE_PREFIX) ? value.slice(MODE_PREFIX.length) : '';
}

/** The picker value of a launch mode key. */
export function modeValue(key: string): string {
  return MODE_PREFIX + key;
}

/** Whether the picked automaton's game is open, or null when its PC does not know which game that is. */
export function gameOpenOf(entry: AutomatonEntry | undefined): boolean | null {
  if ((entry?.game === undefined) || (entry.game.image === '')) {
    return null;
  }
  return entry.game.state === 'open';
}

/** The command data for a picker value: modes and macros go by key and id, never by position. */
export function runData(automaton: string, value: string): { automaton: string; mode: string } | { automaton: string; macro: string } | null {
  if (value.startsWith(MODE_PREFIX)) {
    return { automaton, mode: value.slice(MODE_PREFIX.length) };
  }
  if (value.startsWith(MACRO_PREFIX)) {
    return { automaton, macro: value.slice(MACRO_PREFIX.length) };
  }
  return null;
}

export function canPick(groups: PickerGroup[], value: string): boolean {
  return groups.some((group) => group.options.some((option) => option.value === value));
}

/** Why the cog is greyed out, or '' when it can open. */
export function settingsBlock(online: boolean, entry: AutomatonEntry | undefined): string {
  if (!online) {
    return 'This client is offline';
  }
  if (entry === undefined) {
    return 'Pick an automaton first';
  }
  if (entry.status.state === 'broken') {
    return entry.status.problem;
  }
  if ((entry.manifest === undefined) || !entry.manifest.remoteOps.includes('read')) {
    return 'This automaton has no remote settings';
  }
  return '';
}
