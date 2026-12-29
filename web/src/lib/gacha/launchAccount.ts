/* Which of the automaton's accounts Launch starts on: the one Game notes has selected. A HoYoLAB account and an
   automaton's account slot share no id (the UID never leaves the PC), only the name the user gave both. */

import { filterCards } from '../notes/noteAccounts';
import type { NoteCard } from '../notes/notesTypes';
import type { AccountList } from '../settings/settingsSession';

function nameKey(name: string): string {
  return name.trim().toLowerCase();
}

/** The names Game notes shows for the game, or those it shows at all when none has a card of that game. */
function shownNames(cards: NoteCard[], filter: string, game: string): Set<string> {
  const shown = filterCards(cards, filter);
  const ofGame = shown.filter((card) => card.game === game);
  return new Set((ofGame.length > 0 ? ofGame : shown).map((card) => nameKey(card.accountName)));
}

/** The one account Game notes points at, or else the one the automaton is on. */
export function preselectedAccount({ accounts, active }: AccountList, cards: NoteCard[], filter: string, game: string): string {
  const names = shownNames(cards, filter, game);
  const matching = accounts.filter((account) => names.has(nameKey(account.name)));
  return (matching.length === 1) ? matching[0].id : active;
}
