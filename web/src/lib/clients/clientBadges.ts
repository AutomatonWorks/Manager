/* What a client card says about each automaton (Ultra's clients/badges.js and live_games.js): the header badge, its
   bubble, the "not running" notice for a game left open without its automaton, and the games Close game acts on.
   No DOM here, so all of it is testable. */

import type { AutomatonEntry, ClientInfo, GameState } from '../api';
import { LOCALE } from '../calendar/rows/calendarRows';
import type { PickOption } from '../dialogs/dialogs.svelte';
import { gameName } from '../runs/report/runReport';
import { versionLine } from './clients';

export function gameState(entry: AutomatonEntry): GameState {
  return entry.game?.state ?? 'closed';
}

/** Green while the automaton's game is open on that PC, amber when the game is stuck (a process without a window,
    click to kill) or the manifest is broken. Never lit for an offline PC: what it had is not current. */
export function badgeClass(entry: AutomatonEntry, online: boolean): string {
  if (entry.status.state === 'broken') {
    return 'broken';
  }
  if (!online) {
    return '';
  }
  const state = gameState(entry);
  return state === 'closed' ? '' : state;
}

function stateLine(entry: AutomatonEntry, online: boolean): string {
  if (entry.status.state === 'broken') {
    return `Broken: ${entry.status.problem}`;
  }
  if (!online) {
    return 'PC offline: last known automaton';
  }
  const state = gameState(entry);
  if (state === 'open') {
    return 'Game open';
  }
  return state === 'stuck' ? 'Stuck: process running, no window - click to kill' : 'Game closed';
}

function runLine(entry: AutomatonEntry, client: ClientInfo): string {
  const run = client.run;
  if ((run === null) || (run.state !== 'running') || (run.automaton !== entry.id)) {
    return '';
  }
  const status = run.waitingForUser ? 'Waiting for user' : 'Running';
  return run.step && (run.total > 1) ? `${status} - step ${run.step}/${run.total}` : status;
}

/* What the badge can't fit: which automaton it is, what the green means and which game the PC watches for, both its
   versions, what it is doing, how many of its steps are queued and when a schedule next runs it. No ticking value in
   here, so a poll that changes nothing leaves the bubble alone. */
export function badgeTip(entry: AutomatonEntry, client: ClientInfo, queued: number, next: Date | null = null): string {
  const lines = [entry.id, stateLine(entry, client.online)];
  // the full path answers "why has this stayed grey since the game updated"
  if (entry.game?.exe) {
    lines.push(entry.game.exe);
  } else if (entry.game?.image) {
    lines.push(`Watching ${entry.game.image}`);
  }
  if (entry.manifest !== undefined) {
    lines.push(versionLine(entry.manifest));
  }
  const run = runLine(entry, client);
  if (run) {
    lines.push(run);
  }
  const due = [
    queued > 0 ? `${queued} queued` : '',
    next !== null ? `next ${next.toLocaleString(LOCALE, { weekday: 'short', hour: '2-digit', minute: '2-digit' })} (manager clock)` : '',
  ].filter(Boolean);
  if (due.length > 0) {
    lines.push(due.join(' - '));
  }
  return lines.join('\n');
}

/** Games opened from HoYoPlay, not through their automaton. Hidden mid-run: the run engine is the one starting
    automatons then. */
export function missingAutomatons(client: ClientInfo): string[] {
  const running = client.run?.state === 'running';
  if ((!client.online) || running) {
    return [];
  }
  return client.automatons.filter((entry) => entry.missing === true).map((entry) => entry.id);
}

export interface LiveGame {
  name: string;
  label: string;
  state: GameState;
}

/** The games with a live process, in badge order: what Close game acts on. The automaton dropdown is a run target
    and says nothing about what is open. The label is the automaton's; the pick dialog shows the game's. */
export function liveGames(client: ClientInfo): LiveGame[] {
  return client.automatons
    .map((entry) => ({ name: entry.id, label: entry.id, state: gameState(entry) }))
    .filter((game) => game.state !== 'closed');
}

/** The rows of "Close which game?": the games' names, unless two would read the same: then every one keeps its id. */
export function closeOptions(live: LiveGame[]): PickOption[] {
  const names = live.map((game) => gameName(game.name));
  const ambiguous = new Set(names).size !== names.length;
  return live.map((game, index) => {
    const label = ambiguous ? game.name : names[index];
    const stuck = game.state === 'stuck';
    return { value: game.name, label: stuck ? `${label} (stuck)` : label, action: stuck ? 'Kill process' : 'Close', danger: stuck };
  });
}

/** Close game's tooltip, which says why when it is greyed out. */
export function closeGameTitle(online: boolean, live: LiveGame[]): string {
  if (!online) {
    return 'This client is offline';
  }
  if (live.length === 0) {
    return 'No game is open';
  }
  if (live.length > 1) {
    return 'Pick which of the open games to close';
  }
  return live[0].state === 'stuck' ? `Kill ${live[0].label}'s stuck process` : `Close ${live[0].label}`;
}
