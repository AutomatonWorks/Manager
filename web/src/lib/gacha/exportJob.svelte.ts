import { errorText, refusalText, sendCommand } from '../api';
import { snapshotWindow, type WindowSnapshot } from '../motion/windowGrow';

export const GACHA_TERM: Record<string, string> = { genshin: 'wish', zzz: 'signal', hsr: 'warp' };
const POLL_MS = 2000;
const GIVE_UP_MS = 250_000;

interface GachaState {
  game?: string;
  running: boolean;
  ok: boolean | null;
  url: string;
  output: string;
  error: string;
  hint: string;
  recognized: boolean;
}

export interface GachaResult {
  title: string;
  url: string;
  game: string;
  /** the please-wait dialog, which the popup grows out of */
  from: WindowSnapshot | null;
}

/** The result popup with the URL; null while none shows. */
export const gachaResult = $state<{ current: GachaResult | null }>({ current: null });

function capitalised(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export interface ExportFailure {
  title: string;
  message: string;
  missing?: boolean;
  disconnected?: boolean;
}

function exportFailure(state: GachaState, term: string): ExportFailure {
  const hint = state.hint ? ` ${state.hint}` : '';
  const raw = !state.recognized && state.output ? `\n\n---\n${state.output}` : '';
  return {
    title: `The ${term} export failed`,
    message: `${state.error || 'no reason given'}${hint}${raw}`,
    missing: state.recognized,
  };
}

/** Both the direct export and the guided retry use the same client job and result popup.
 * Closing the owner stops polling and discards late replies, but leaves the PC's job alone. */
export async function runExport(
  clientId: string, host: string, game: string, owner: string, active: () => boolean,
): Promise<ExportFailure | null> {
  const term = GACHA_TERM[game] ?? 'gacha';
  const wrongGame = { title: 'Export busy', message: `Another game is being exported on ${host}. Try again when it finishes.` };
  gachaResult.current = null;
  try {
    const started = await sendCommand(clientId, 'export_gacha', { game });
    if (started.game && (started.game !== game)) {
      return wrongGame;
    }
    if (started.ok === false) {
      return { title: "Couldn't start the export", message: refusalText(started) };
    }
  } catch (error) {
    return { title: "Couldn't start the export", message: errorText(error) };
  }

  const deadline = Date.now() + GIVE_UP_MS;
  while (active()) {
    await new Promise<void>((resolve) => setTimeout(resolve, POLL_MS));
    if (!active()) {
      return null;
    }
    let state: GachaState;
    try {
      state = (await sendCommand(clientId, 'gacha_result', {})) as unknown as GachaState;
    } catch (error) {
      return {
        title: 'Lost contact with the client', disconnected: true,
        message: `${host} stopped answering mid-export.\n\n${errorText(error)}`,
      };
    }
    if (!active()) {
      return null;
    }
    if (state.game && (state.game !== game)) {
      return wrongGame;
    }
    if (!state.running) {
      if (state.ok && state.url) {
        const waiting = document.querySelector<HTMLElement>(`#${owner} .modal`);
        const from = waiting === null ? null : snapshotWindow(waiting);
        gachaResult.current = { title: `${capitalised(term)} history`, url: state.url, game, from };
        return null;
      }
      return exportFailure(state, term);
    }
    if (Date.now() > deadline) {
      return {
        title: 'Still running',
        message: `${host} is still working after ${Math.round(GIVE_UP_MS / 1000)}s. Check the client's own window; the script may be waiting on it.`,
      };
    }
  }
  return null;
}
