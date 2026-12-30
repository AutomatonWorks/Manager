/* Which of the automaton's accounts Launch starts on: the one Game notes has selected. A HoYoLAB account and an
   automaton's account slot share the in-game UID; without one in the slot, only the name the user gave both. */

import { filterCards } from '../notes/noteAccounts';
import type { NoteCard } from '../notes/notesTypes';
import type { AccountList } from '../settings/settingsSession';

function nameKey(name: string): string {
  return name.trim().toLowerCase();
}

/** The one account Game notes points at, or else the one the automaton is on. */
export function preselectedAccount({ accounts, active }: AccountList, cards: NoteCard[], filter: string, game: string): string {
  const shown = filterCards(cards, filter);
  const ofGame = shown.filter((card) => card.game === game);
  const keys = new Set(ofGame.map((card) => card.key));
  const slotKeys = new Set(accounts.map((account) => `${game}:${account.uid ?? ''}`));
  // with no card of that game, the name is all there is; a card whose UID a slot has is that slot's alone
  const named = ofGame.length > 0 ? ofGame.filter((card) => !slotKeys.has(card.key)) : shown;
  const names = new Set(named.map((card) => nameKey(card.accountName)));
  const matching = accounts.filter((account) =>
    (keys.size > 0) && (account.uid !== undefined) ? keys.has(`${game}:${account.uid}`) : names.has(nameKey(account.name)));
  return (matching.length === 1) ? matching[0].id : active;
}
