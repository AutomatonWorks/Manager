import { describe, expect, it } from 'vitest';
import { movedItem } from '../listOrder';
import { inOrder, movedCard } from './accountOrder';

describe('movedItem', () => {
  it('moves an item one place or many, the others keeping their order', () => {
    expect(movedItem(['a', 'b', 'c'], 1, 0)).toEqual(['b', 'a', 'c']);
    expect(movedItem(['a', 'b', 'c'], 0, 2)).toEqual(['b', 'c', 'a']);
    expect(movedItem(['a', 'b', 'c'], 2, 0)).toEqual(['c', 'a', 'b']);
  });
});

describe('movedCard', () => {
  // two games interleaved by dragging: z1 g1 z2 g2
  const order = ['zzz:1', 'genshin:1', 'zzz:2', 'genshin:2'];

  it('moves a card within its game, the other game keeping its places', () => {
    expect(movedCard(order, ['zzz:1', 'zzz:2'], 1, 0)).toEqual(['zzz:2', 'genshin:1', 'zzz:1', 'genshin:2']);
    expect(movedCard([...order, 'zzz:3'], ['zzz:1', 'zzz:2', 'zzz:3'], 0, 2)).toEqual(['zzz:2', 'genshin:1', 'zzz:3', 'genshin:2', 'zzz:1']);
  });

  it('leaves out a card the order does not know', () => {
    expect(movedCard(order, ['zzz:1', 'zzz:2', 'zzz:new'], 2, 0)).toEqual(order);
  });
});

describe('inOrder', () => {
  it('sorts by the order, unknown keys last as they came', () => {
    const items = [{ key: 'x' }, { key: 'b' }, { key: 'a' }];
    expect(inOrder(items, ['a', 'b']).map((item) => item.key)).toEqual(['a', 'b', 'x']);
  });
});
