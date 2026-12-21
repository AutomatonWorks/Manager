/* What a card's Run tab currently has picked (Ultra's pickers.js): the automaton, the mode or macro and the end
   action, each falling back when it no longer exists on that PC. The Run tab and the Schedules tab's "Schedule run"
   read the same pick. */

import type { AutomatonEntry, ClientInfo } from '../../api';
import { canPick, gameOpenOf, modeKey, runOptions, type PickerGroup } from '../../clients/clients';
import type { QueueStep, Selection } from '../../dashboard/dashboardState.svelte';
import { inGameFinish } from './finish';

export interface RunPick {
  automatonId: string;
  entry: AutomatonEntry | undefined;
  gameOpen: boolean | null;
  groups: PickerGroup[];
  /** the picker value ('mode:<key>' or 'macro:<id>'), '' when nothing valid is picked */
  pick: string;
  /** the mode ends in the game on purpose, so Close game is not offered */
  endsInGame: boolean;
  finish: string;
}

export function currentPick(client: ClientInfo, saved: Selection): RunPick {
  // a pick that vanished from the client's data falls back instead of pointing at nothing
  const automatonId = client.automatons.some((entry) => entry.id === saved.automaton) ? (saved.automaton ?? '') : (client.automatons[0]?.id ?? '');
  const entry = client.automatons.find((candidate) => candidate.id === automatonId);
  const gameOpen = gameOpenOf(entry);
  const groups = runOptions(entry?.manifest, gameOpen);
  const pick = (saved.automaton === automatonId) && canPick(groups, saved.mode ?? '') ? (saved.mode ?? '') : '';
  const endsInGame = entry?.manifest?.launchModes.find((mode) => mode.key === modeKey(pick))?.endsInGame ?? false;
  return { automatonId, entry, gameOpen, groups, pick, endsInGame, finish: inGameFinish(saved.onFinish, endsInGame) };
}

/** The pick as one step to schedule; a macro has no launch mode, so it is never one. */
export function pickedStep(pick: RunPick): QueueStep {
  return { automaton: pick.automatonId, mode: modeKey(pick.pick), onFinish: pick.finish };
}
