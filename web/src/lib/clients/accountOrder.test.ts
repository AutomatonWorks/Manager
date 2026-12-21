import { describe, expect, it } from 'vitest';
import { inOrder, movedCard, movedId } from './accountOrder';

describe('movedId', () => {
  it('swaps an id with its neighbour', () => {
    expect(movedId(['a', 'b', 'c'], 1, -1)).toEqual(['b', 'a', 'c']);
    expect(movedId(['a', 'b', 'c'], 1, 1)).toEqual(['a', 'c', 'b']);
  });
});

describe('movedCard', () => {
  // two games interleaved by dragging: z1 g1 z2 g2
  const order = ['zzz:1', 'genshin:1', 'zzz:2', 'genshin:2'];

  it('swaps a card with the next one of its game, the other game keeping its places', () => {
    expect(movedCard(order, ['zzz:1', 'zzz:2'], 'zzz:2', -1)).toEqual(['zzz:2', 'genshin:1', 'zzz:1', 'genshin:2']);
  });

  it('a card at the edge of its game stays put', () => {
    expect(movedCard(order, ['zzz:1', 'zzz:2'], 'zzz:1', -1)).toBe(order);
  });
});

describe('inOrder', () => {
  it('sorts by the order, unknown keys last as they came', () => {
    const items = [{ key: 'x' }, { key: 'b' }, { key: 'a' }];
    expect(inOrder(items, ['a', 'b']).map((item) => item.key)).toEqual(['a', 'b', 'x']);
  });
});
