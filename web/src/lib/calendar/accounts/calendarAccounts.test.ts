import { describe, expect, it } from 'vitest';
import {
  accountSections,
  accountWho,
  effectiveTracking,
  hasSeveralTracked,
  itemAccountOptions,
  offersAccountChoice,
  scopedPayload,
  trackingOptions,
} from './calendarAccounts';
import { makePayload, makeRow } from '../calendarFixture';
import type { CalendarPayload } from '../calendarTypes';

const main = { id: 'one', name: 'Main', nickname: 'Zelda' };
const alt = { id: 'two', name: 'Alt', nickname: '' };
const NOW = 1_000;

function twoAccounts(tracking = ''): CalendarPayload {
  const rows = [
    makeRow({ key: 'zzz:a', fileKey: 'zzz:a', account: 'one', endTime: NOW + 100 }),
    makeRow({ key: 'zzz:a', fileKey: 'zzz:a', account: 'two', endTime: NOW + 100, done: true }),
    makeRow({ key: 'zzz:b', fileKey: 'zzz:b', account: 'two', endTime: NOW + 100 }),
  ];
  return { ...makePayload(rows), accounts: { zzz: [main, alt] }, tracking };
}

describe('the Tracking filter', () => {
  it('is offered only when more than one named account is tracked', () => {
    expect(hasSeveralTracked(twoAccounts())).toBe(true);
    expect(hasSeveralTracked({ ...twoAccounts(), accounts: { zzz: [main] } })).toBe(false);
    expect(hasSeveralTracked({ ...twoAccounts(), accounts: { zzz: [{ id: '', name: '', nickname: '' }] } })).toBe(false);
  });

  it('lists All accounts, then each account with its games and open items', () => {
    const options = trackingOptions(twoAccounts(), NOW);
    expect(options.map((option) => [option.id, option.label, option.badges, option.count])).toEqual([
      ['', 'All accounts', undefined, '2 open'],
      ['one', 'Main', ['ZZZ'], '1 open'],
      ['two', 'Alt', ['ZZZ'], '1 open'],
    ]);
  });

  it('falls back to every account when the stored one is not tracked', () => {
    expect(effectiveTracking(twoAccounts('two'))).toBe('two');
    expect(effectiveTracking(twoAccounts('gone'))).toBe('');
  });

  it('narrows the rows and each card\'s accounts to the chosen account', () => {
    const scoped = scopedPayload(twoAccounts(), 'two');
    expect(scoped.items.zzz?.map((row) => row.key)).toEqual(['zzz:a', 'zzz:b']);
    expect(scoped.accounts.zzz).toEqual([alt]);
    expect(scopedPayload(twoAccounts(), 'one').items.zzz).toHaveLength(1);
    const payload = twoAccounts();
    expect(scopedPayload(payload, '')).toBe(payload);
  });
});

describe('card sections', () => {
  it('gives each account its own rows, in account order', () => {
    const payload = twoAccounts();
    const sections = accountSections([alt, main], payload.items.zzz ?? []);
    expect(sections.map((section) => [section.account.id, section.rows.length])).toEqual([['two', 2], ['one', 1]]);
  });
});

describe('Manage and the item modal', () => {
  it('describes an account by nickname and level as far as known', () => {
    const base = { id: 'one', name: 'Main', nickname: 'Zelda', level: 42, open: 3, tracked: true };
    expect(accountWho(base)).toBe('Zelda Lv42');
    expect(accountWho({ ...base, nickname: null, level: null })).toBe('');
    expect(accountWho({ ...base, nickname: null })).toBe('Lv42');
  });

  it('leaves out a nickname that only repeats the account name', () => {
    const base = { id: 'one', name: ' Main ', nickname: '  mAIN ', level: 42, open: 3, tracked: true };
    expect(accountWho(base)).toBe('Lv42');
    expect(accountWho({ ...base, level: null })).toBe('');
    expect(accountWho({ ...base, nickname: 'Main 2' })).toBe('Main 2 Lv42');
  });

  it('offers a user item one account or all of the game\'s, only with several accounts', () => {
    expect(offersAccountChoice([main, alt])).toBe(true);
    expect(offersAccountChoice([main])).toBe(false);
    expect(itemAccountOptions('ZZZ', [main, alt]).map((option) => option.label)).toEqual(['All ZZZ accounts', 'Main', 'Alt']);
  });
});
