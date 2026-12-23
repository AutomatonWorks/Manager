import { expect, test } from 'vitest';
import { effectiveFilter, NO_ACCOUNTS, toggleAccount } from './accountFilter';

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
