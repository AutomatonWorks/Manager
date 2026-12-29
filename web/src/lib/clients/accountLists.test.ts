import { describe, expect, it } from 'vitest';
import { parseLists } from './accountLists.svelte';

const LIST = { accounts: [{ id: '0', name: 'Main' }], active: '0' };

describe('the kept account lists', () => {
  it('come back as they were saved', () => {
    expect(parseLists(JSON.stringify({ 'pc/ZZZ-Automaton': LIST }))).toEqual([['pc/ZZZ-Automaton', LIST]]);
  });

  it('drop what is not a list, and survive an empty or broken save', () => {
    expect(parseLists(JSON.stringify({ a: null, b: { accounts: 1 }, c: LIST }))).toEqual([['c', LIST]]);
    expect(parseLists(null)).toEqual([]);
    expect(parseLists('null')).toEqual([]);
    expect(parseLists('{broken')).toEqual([]);
  });
});
