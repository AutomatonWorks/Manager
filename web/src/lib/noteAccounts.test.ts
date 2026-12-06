import { describe, expect, it } from 'vitest';
import { ALL_ACCOUNTS, accountOptions, effectiveAccount, filterCards, hasSeveralAccounts } from './noteAccounts';
import type { NoteCard } from './notesTypes';

function card(game: string, label: string, account: string, accountName: string): NoteCard {
  return { key: `${game}:${account}`, game, label, account, accountName, header: '', error: null, lines: [] };
}

const MAIN_GENSHIN = card('genshin', 'Genshin Impact', 'a1', 'Nirvash');
const ALT_GENSHIN = card('genshin', 'Genshin Impact', 'a2', 'Reroll 2');
const MAIN_ZZZ = card('zzz', 'Zenless Zone Zero', 'a1', 'Nirvash');
const CARDS = [MAIN_GENSHIN, ALT_GENSHIN, MAIN_ZZZ];

describe('the Account filter', () => {
  it('is offered only when more than one account has cards', () => {
    expect(hasSeveralAccounts(CARDS)).toBe(true);
    expect(hasSeveralAccounts([MAIN_GENSHIN, MAIN_ZZZ])).toBe(false);
    expect(hasSeveralAccounts([])).toBe(false);
  });

  it('offers every account first, then each account with its games and card count', () => {
    expect(accountOptions(CARDS)).toEqual([
      { id: ALL_ACCOUNTS, label: 'All accounts', count: '3 cards', separator: true },
      { id: 'a1', label: 'Nirvash', description: 'Genshin Impact, Zenless Zone Zero', count: '2 cards' },
      { id: 'a2', label: 'Reroll 2', description: 'Genshin Impact', count: '1 card' },
    ]);
  });

  it('narrows the cards to one account, and every account shows them all', () => {
    expect(filterCards(CARDS, 'a2')).toEqual([ALT_GENSHIN]);
    expect(filterCards(CARDS, ALL_ACCOUNTS)).toEqual(CARDS);
  });

  it('falls back to every account when the remembered one has no cards left', () => {
    expect(effectiveAccount(CARDS, 'a2')).toBe('a2');
    expect(effectiveAccount([MAIN_GENSHIN, MAIN_ZZZ], 'a2')).toBe(ALL_ACCOUNTS);
  });
});
