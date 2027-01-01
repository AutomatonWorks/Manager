import { expect, test } from 'vitest';
import { allAccountsCheck, effectiveFilter, NO_ACCOUNTS, partialLabel, toggleAccount } from './accountFilter';

test('each click toggles only that account', () => {
  const ids = ['a', 'b', 'c', 'd', 'e'];
  const four = toggleAccount(ids, '', 'c');
  expect(four).toBe('a,b,d,e');
  expect(toggleAccount(ids, four, 'c')).toBe('');
  expect(toggleAccount(ids, 'a', 'c')).toBe('a,c');
  expect(toggleAccount(ids, 'a', 'a')).toBe(NO_ACCOUNTS);
  expect(toggleAccount(ids, NO_ACCOUNTS, 'e')).toBe('e');
  expect(toggleAccount(ids, '', '')).toBe(NO_ACCOUNTS);
  expect(toggleAccount(ids, four, '')).toBe('');
  expect(effectiveFilter(ids, 'a,missing,c')).toBe('a,c');
});

test('All accounts is ticked, partial or empty', () => {
  expect(allAccountsCheck(3, 3)).toBe('all');
  expect(allAccountsCheck(2, 3)).toBe('some');
  expect(allAccountsCheck(0, 3)).toBe('none');
});

test('a partial selection says how many of the total', () => {
  expect(partialLabel(2, 3)).toBe('2 of 3 accounts');
});
