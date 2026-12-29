import { describe, expect, it } from 'vitest';
import { moveCard } from './noteOrder';

const KEYS = ['zzz:1', 'genshin:2', 'hsr:3', 'zzz:4'];

describe('moveCard', () => {
  it('moving back takes the target slot and pushes the target forward', () => {
    expect(moveCard(KEYS, 'zzz:4', 'genshin:2')).toEqual(['zzz:1', 'zzz:4', 'genshin:2', 'hsr:3']);
  });

  it('moving forward takes the target slot and pulls the target back', () => {
    expect(moveCard(KEYS, 'zzz:1', 'hsr:3')).toEqual(['genshin:2', 'hsr:3', 'zzz:1', 'zzz:4']);
  });

  it('swaps neighbours either way', () => {
    expect(moveCard(KEYS, 'genshin:2', 'hsr:3')).toEqual(['zzz:1', 'hsr:3', 'genshin:2', 'zzz:4']);
    expect(moveCard(KEYS, 'hsr:3', 'genshin:2')).toEqual(['zzz:1', 'hsr:3', 'genshin:2', 'zzz:4']);
  });

  it('keeps the cards a filter hides where they were', () => {
    expect(moveCard(['a', 'hidden', 'c'], 'a', 'c', ['a', 'c'])).toEqual(['c', 'hidden', 'a']);
    expect(moveCard(['a', 'hidden', 'c', 'd'], 'd', 'a', ['a', 'c', 'd'])).toEqual(['d', 'hidden', 'a', 'c']);
  });

  it('leaves the order alone for a drop on itself or an unknown card', () => {
    expect(moveCard(KEYS, 'hsr:3', 'hsr:3')).toEqual(KEYS);
    expect(moveCard(KEYS, 'hsr:3', 'gone:9')).toEqual(KEYS);
  });
});
