/* What a client card says, worked out from the API data alone: the state pill, the automaton badges and
   their bubbles, the run facts, and the options of the run picker. No DOM here, so all of it is testable. */

import type { AutomatonEntry, ClientInfo, MacroDef, Manifest } from './api';
import { ago } from './format';

/** Never offered from the dashboard: it opens the automaton's own menu on the PC. */
export const LAUNCH_MENU_KEY = 'launch_menu';
const MODE_PREFIX = 'mode:';
const MACRO_PREFIX = 'macro:';
const NEEDS_GUI_SUFFIX = ' (needs someone at the PC)';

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

export function statePill(client: ClientInfo, nowSeconds: number): { cls: string; text: string } {
  if (client.online) {
    return { cls: 'online', text: 'online' };
  }
  return { cls: 'offline', text: `offline - ${ago(nowSeconds - client.lastSeen)}` };
}

/** Green while the automaton is open on that PC, amber when its manifest is broken. Never green offline. */
export function badgeClass(entry: AutomatonEntry, online: boolean): string {
  if (entry.status.state === 'broken') {
    return 'broken';
  }
  if (online && ((entry.status.state === 'idle') || (entry.status.state === 'running'))) {
    return 'open';
  }
  return '';
}

function stateLine(entry: AutomatonEntry, online: boolean): string {
  const status = entry.status;
  if (status.state === 'broken') {
    return `Broken: ${status.problem}`;
  }
  if (!online) {
    return 'PC offline: last known automaton';
  }
  return status.state === 'closed' ? 'Automaton closed' : 'Automaton open';
}

export function versionLine(manifest: Manifest): string {
  return `v${manifest.appVersion} - commons ${manifest.commonsVersion}`;
}

function runLine(entry: AutomatonEntry): string {
  const status = entry.status;
  if ((status.state !== 'idle') && (status.state !== 'running')) {
    return '';
  }
  if (status.state === 'running') {
    const what = [status.macro, status.step].filter(Boolean).join(' - ');
    return what ? `Running - ${what}` : 'Running';
  }
  if (status.lastEnd !== null) {
    const action = status.lastEnd.action ? ` (${status.lastEnd.action})` : '';
    return `Last run: ${status.lastEnd.status}${action}`;
  }
  return '';
}

/* What the badge can't fit: which automaton it is, both its versions, what it is doing. No ticking value in
   here, so a poll that changes nothing leaves the bubble alone. */
export function badgeTip(entry: AutomatonEntry, online: boolean): string {
  const lines = [entry.id, stateLine(entry, online)];
  if (entry.manifest !== undefined) {
    lines.push(versionLine(entry.manifest));
  }
  // an offline PC's run state is stale: never show it as running
  const run = online ? runLine(entry) : '';
  if (run) {
    lines.push(run);
  }
  return lines.join('\n');
}

export interface RunFact {
  label: 'Run' | 'Last run';
  cls: 'run-live' | 'run-done' | 'run-halted';
  automaton: string;
  text: string;
  startedAt: number | null;
}

function liveFacts(client: ClientInfo): RunFact[] {
  const facts: RunFact[] = [];
  for (const entry of client.automatons) {
    const status = entry.status;
    if (status.state === 'running') {
      facts.push({
        label: 'Run',
        cls: 'run-live',
        automaton: entry.id,
        text: [status.macro, status.step].filter(Boolean).join(' - ') || 'in progress',
        startedAt: status.run?.startedAt ?? null,
      });
    }
  }
  return facts;
}

function lastRunFact(client: ClientInfo): RunFact[] {
  let latest: RunFact | null = null;
  let latestAt = -Infinity;
  for (const entry of client.automatons) {
    const status = entry.status;
    if (((status.state === 'idle') || (status.state === 'running')) && (status.lastEnd !== null)) {
      if (status.lastEnd.at > latestAt) {
        latestAt = status.lastEnd.at;
        const action = status.lastEnd.action ? ` (${status.lastEnd.action})` : '';
        latest = {
          label: 'Last run',
          cls: status.lastEnd.status === 'completed' ? 'run-done' : 'run-halted',
          automaton: entry.id,
          text: `${status.lastEnd.status}${action}`,
          startedAt: null,
        };
      }
    }
  }
  return latest === null ? [] : [latest];
}

/** The runs in progress, else the last one that ended. Nothing for an offline PC: what it had is stale. */
export function runFacts(client: ClientInfo): RunFact[] {
  if (!client.online) {
    return [];
  }
  const live = liveFacts(client);
  return live.length > 0 ? live : lastRunFact(client);
}

export interface PickerOption {
  value: string;
  label: string;
  disabled: boolean;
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
  /** true when the automaton has macros with a stage picker: the ZZZ-style modal, else only the preset picker */
  amountPicker: boolean;
}

/** What the Run button opens for a picker value, or null when the run needs no stage. */
export function stageTarget(manifest: Manifest | undefined, value: string): StageTarget | null {
  if (manifest === undefined) {
    return null;
  }
  const amountPicker = manifest.macros.some((macro) => macroFlow(macro) !== null);
  if (value.startsWith(MODE_PREFIX)) {
    const mode = manifest.launchModes.find((candidate) => candidate.key === value.slice(MODE_PREFIX.length));
    return (mode !== undefined) && mode.needsStage ? { flow: 'preset', key: mode.key, label: mode.label, amountPicker } : null;
  }
  const macro = manifest.macros.find((candidate) => MACRO_PREFIX + candidate.id === value);
  const flow = macro === undefined ? null : macroFlow(macro);
  return (macro !== undefined) && (flow !== null) ? { flow, key: macro.id, label: macro.label, amountPicker } : null;
}

/** The run picker: the launch modes in manifest order, then the macros grouped by their menu section. */
export function runOptions(manifest: Manifest | undefined): PickerGroup[] {
  if (manifest === undefined) {
    return [];
  }
  const groups: PickerGroup[] = [];
  const modes = manifest.launchModes
    .filter((mode) => mode.key !== LAUNCH_MENU_KEY)
    .map((mode) => ({ value: MODE_PREFIX + mode.key, label: mode.label, disabled: false }));
  if (modes.length > 0) {
    groups.push({ label: 'Launch modes', options: modes });
  }
  const sections = new Map<string, PickerOption[]>();
  for (const macro of manifest.macros) {
    const section = macro.section || 'Macros';
    // a macro that needs someone at the PC runs remotely only through its stage picker
    const blocked = macro.needsGui && (macroFlow(macro) === null);
    const option = {
      value: MACRO_PREFIX + macro.id,
      label: blocked ? macro.label + NEEDS_GUI_SUFFIX : macro.label,
      disabled: blocked,
    };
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

/** The command data for a picker value: modes and macros go by key and id, never by position. */
export function runData(automaton: string, value: string): Record<string, string> | null {
  if (value.startsWith(MODE_PREFIX)) {
    return { automaton, mode: value.slice(MODE_PREFIX.length) };
  }
  if (value.startsWith(MACRO_PREFIX)) {
    return { automaton, macro: value.slice(MACRO_PREFIX.length) };
  }
  return null;
}

export function canPick(groups: PickerGroup[], value: string): boolean {
  return groups.some((group) => group.options.some((option) => (option.value === value) && !option.disabled));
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
