import { describe, expect, test } from 'vitest';
import type { ItemBox } from '../../motion/dragReorder';
import { makeRoom, targetAt } from './noteCardSlots';

function box(key: string, left: number, top: number, width = 100): ItemBox {
  return { key, left, top, width, height: 50 };
}

const GRID = [box('a', 0, 0), box('b', 110, 0), box('c', 0, 60), box('d', 110, 60)];

describe('makeRoom', () => {
  test('dragging the first card to the last place moves every other one back a place', () => {
    const offsets = makeRoom(GRID, 'a', 'd');
    expect(offsets.get('b')).toEqual({ x: -110, y: 0 });
    expect(offsets.get('c')).toEqual({ x: 110, y: -60 });
    expect(offsets.get('d')).toEqual({ x: -110, y: 0 });
    expect(offsets.get('a')).toEqual({ x: 110, y: 60 });
  });

  test('no target leaves every card where it was', () => {
    expect([...makeRoom(GRID, 'a', null).values()]).toEqual(GRID.map(() => ({ x: 0, y: 0 })));
  });

  test('cards of different widths keep them, side by side', () => {
    const offsets = makeRoom([box('a', 0, 0, 200), box('b', 210, 0, 90)], 'b', 'a');
    expect(offsets.get('b')).toEqual({ x: -210, y: 0 });
    expect(offsets.get('a')).toEqual({ x: 100, y: 0 });
  });
});

describe('targetAt', () => {
  test('a card names itself, the dragged one names none', () => {
    expect(targetAt(GRID, 'a', 150, 20, null)).toBe('b');
    expect(targetAt(GRID, 'a', 20, 20, 'b')).toBeNull();
  });

  test('a gap between cards keeps the last target, leaving the cards drops it', () => {
    expect(targetAt(GRID, 'a', 105, 20, 'b')).toBe('b');
    expect(targetAt(GRID, 'a', 150, 400, 'b')).toBeNull();
  });
});
