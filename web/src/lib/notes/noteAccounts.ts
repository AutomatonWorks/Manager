/* Game notes' Account filter: the options it offers, built from the cards on screen, and the cards it lets through.
   ALL_ACCOUNTS shows every card; a filter naming an account that no longer has cards shows every card too. */

import { effectiveFilter, includesAccount } from '../accountFilter';
import type { DropdownOption } from '../dialogs/dropdown';
import { gameTag } from '../gameTags';
import type { NoteCard } from './notesTypes';

export const ALL_ACCOUNTS = '';

export function cardsLabel(count: number): string {
  return (count === 1) ? '1 card' : `${count} cards`;
}

/** The accounts with cards, in the order their first card appears. */
function accountsOf(cards: NoteCard[]): { id: string; name: string; cards: NoteCard[] }[] {
  const byId = new Map<string, { id: string; name: string; cards: NoteCard[] }>();
  for (const card of cards) {
    const entry = byId.get(card.account) ?? { id: card.account, name: card.accountName, cards: [] };
    entry.cards.push(card);
    byId.set(card.account, entry);
  }
  return [...byId.values()];
}

/** The filter is offered only when more than one account has cards. */
export function hasSeveralAccounts(cards: NoteCard[]): boolean {
  return accountsOf(cards).length > 1;
}

/** "All accounts" first (with a separator after it), then one option per account: its games and its card count. */
export function accountOptions(cards: NoteCard[]): DropdownOption[] {
  const all: DropdownOption = { id: ALL_ACCOUNTS, label: 'All accounts', count: cardsLabel(cards.length), separator: true };
  const accounts = accountsOf(cards).map((account) => ({
    id: account.id,
    label: account.name,
    badges: [...new Set(account.cards.map((card) => gameTag(card.game)))],
    count: cardsLabel(account.cards.length),
  }));
  return [all, ...accounts];
}

/** The filter in force: a remembered account without cards falls back to every account. */
export function effectiveAccount(cards: NoteCard[], wanted: string): string {
  return effectiveFilter(accountsOf(cards).map((account) => account.id), wanted);
}

export function filterCards(cards: NoteCard[], account: string): NoteCard[] {
  return (account === ALL_ACCOUNTS) ? cards : cards.filter((card) => includesAccount(account, card.account));
}
