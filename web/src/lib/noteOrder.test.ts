import { describe, expect, it } from 'vitest';
import { moveCard } from './noteOrder';

const KEYS = ['zzz:1', 'genshin:2', 'hsr:3', 'zzz:4'];

describe('moveCard', () => {
  it('puts the dragged card before the target', () => {
    expect(moveCard(KEYS, 'zzz:4', 'genshin:2', false)).toEqual(['zzz:1', 'zzz:4', 'genshin:2', 'hsr:3']);
  });

  it('puts the dragged card after the target', () => {
    expect(moveCard(KEYS, 'zzz:1', 'hsr:3', true)).toEqual(['genshin:2', 'hsr:3', 'zzz:1', 'zzz:4']);
  });

  it('leaves the order alone for a drop on itself or an unknown card', () => {
    expect(moveCard(KEYS, 'hsr:3', 'hsr:3', true)).toEqual(KEYS);
    expect(moveCard(KEYS, 'hsr:3', 'gone:9', false)).toEqual(KEYS);
  });
});
