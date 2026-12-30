import { describe, expect, it } from 'vitest';
import { NO_ACCOUNTS } from '../accountFilter';
import { ALL_ACCOUNTS } from '../notes/noteAccounts';
import type { NoteCard } from '../notes/notesTypes';
import { preselectedAccount } from './launchAccount';

function card(game: string, account: string, accountName: string): NoteCard {
  return { key: `${game}:${account}`, game, label: game, account, accountName, header: '', error: null, lines: [] };
}

const MAIN = { id: '0', name: 'Nirvash' };
const MAIN_AT_1 = { id: '1', name: 'Nirvash' };
const ALT = { id: '1', name: 'Reroll 2' };
const SLOTS = { accounts: [ALT, MAIN], active: '1' };
const ON_MAIN = { ...SLOTS, active: '0' };
const CARDS = [card('genshin', 'a1', 'Nirvash'), card('genshin', 'a2', 'Reroll 2'), card('zzz', 'a1', 'Nirvash')];

describe('preselectedAccount', () => {
  it('is the account selected in Game notes', () => {
    expect(preselectedAccount(SLOTS, CARDS, 'a1', 'genshin')).toBe('0');
    expect(preselectedAccount(ON_MAIN, CARDS, 'a2', 'genshin')).toBe('1');
  });

  it('is the only account with a card of the game when every account shows', () => {
    expect(preselectedAccount(SLOTS, CARDS, ALL_ACCOUNTS, 'zzz')).toBe('0');
  });

  it('is the selected account even without a card of that game', () => {
    expect(preselectedAccount(ON_MAIN, CARDS, 'a2', 'zzz')).toBe('1');
  });

  it('is the active account when several are shown', () => {
    expect(preselectedAccount(SLOTS, CARDS, ALL_ACCOUNTS, 'genshin')).toBe('1');
    expect(preselectedAccount(ON_MAIN, CARDS, ALL_ACCOUNTS, 'genshin')).toBe('0');
  });

  it('is the active account when no name matches or none is selected', () => {
    expect(preselectedAccount(SLOTS, [card('zzz', 'a3', 'Other')], ALL_ACCOUNTS, 'zzz')).toBe('1');
    expect(preselectedAccount(SLOTS, CARDS, NO_ACCOUNTS, 'zzz')).toBe('1');
  });

  it('goes by the UID over the name, for the slots that have one', () => {
    const cards = [card('zzz', '800000001', 'Nirvash')];
    const swapped = { accounts: [{ ...MAIN, uid: '800000002' }, { ...ALT, uid: '800000001' }], active: '0' };
    expect(preselectedAccount(swapped, cards, ALL_ACCOUNTS, 'zzz')).toBe('1');
    expect(preselectedAccount({ accounts: [{ ...ALT, uid: '800000002' }, MAIN], active: '1' }, cards, ALL_ACCOUNTS, 'zzz')).toBe('0');
    // no card of the game: back to the names
    expect(preselectedAccount({ ...swapped, active: '1' }, cards, ALL_ACCOUNTS, 'genshin')).toBe('0');
  });

  it('leaves the name of a card to nobody else once a slot has its UID', () => {
    const accounts = [{ id: '0', name: 'Old', uid: '800000001' }, MAIN_AT_1, { id: '2', name: 'Third', uid: '800000003' }];
    const ofMain = card('zzz', '800000001', 'Nirvash');
    expect(preselectedAccount({ accounts, active: '2' }, [ofMain], ALL_ACCOUNTS, 'zzz')).toBe('0');
    // a second card that only a name matches makes it two accounts again
    const named = { accounts: [accounts[0], { id: '1', name: 'Reroll 2' }, accounts[2]], active: '2' };
    expect(preselectedAccount(named, [ofMain, card('zzz', '800000009', 'Reroll 2')], ALL_ACCOUNTS, 'zzz')).toBe('2');
  });

  it('ignores the case and the spaces around a name', () => {
    expect(preselectedAccount({ accounts: [{ id: '0', name: ' nirvash ' }, ALT], active: '1' }, CARDS, 'a1', 'zzz')).toBe('0');
  });
});
