import { describe, expect, it } from 'vitest';
import { GAP_PX, MIN_CARD_PX, addMissing, freezeShares, parseLayout, stepShares, type Layout } from './noteWidths';

const UNIT = 1000 + GAP_PX;
const FLOOR = (MIN_CARD_PX + GAP_PX) / UNIT;

function pair(): Layout {
  return { a: { share: 0.5, base: 0.5 }, b: { share: 0.5, base: 0.5 } };
}

describe('stepShares with a card after it', () => {
  it('trades width: what one card gains the next loses', () => {
    const layout = pair();
    const moved = stepShares({ layout, key: 'a', nextKey: 'b', lineCount: 2, px: 100, unit: UNIT, spaceRight: 0 });
    expect(moved).toBeCloseTo(100);
    expect(layout.a.share + layout.b.share).toBeCloseTo(1);
    expect(layout.a.share).toBeCloseTo(0.5 + (100 / UNIT));
  });

  it('stops when the next card reaches the minimum width', () => {
    const layout = pair();
    stepShares({ layout, key: 'a', nextKey: 'b', lineCount: 2, px: 5000, unit: UNIT, spaceRight: 0 });
    expect(layout.b.share).toBeCloseTo(FLOOR);
    expect(layout.a.share).toBeCloseTo(1 - FLOOR);
  });

  it('stops shrinking at the minimum width', () => {
    const layout = pair();
    stepShares({ layout, key: 'a', nextKey: 'b', lineCount: 2, px: -5000, unit: UNIT, spaceRight: 0 });
    expect(layout.a.share).toBeCloseTo(FLOOR);
    expect(layout.b.share).toBeCloseTo(1 - FLOOR);
  });
});

describe('stepShares on the last card of a line', () => {
  it('grows only into the room left, half a pixel short', () => {
    const layout: Layout = { a: { share: 0.4, base: 0.4 }, b: { share: 0.4, base: 0.4 } };
    const moved = stepShares({ layout, key: 'b', nextKey: null, lineCount: 2, px: 900, unit: UNIT, spaceRight: 200 });
    expect(moved).toBeCloseTo(199.5);
    expect(layout.a.share).toBe(0.4);
  });

  it('never grows past where it started when alone on its line', () => {
    const layout: Layout = { a: { share: 0.3, base: 0.5 } };
    const moved = stepShares({ layout, key: 'a', nextKey: null, lineCount: 1, px: 900, unit: UNIT, spaceRight: 900 });
    expect(moved).toBeCloseTo(0.2 * UNIT);
    expect(layout.a.share).toBeCloseTo(0.5);
  });

  it('can shrink and grows back no further than its base', () => {
    const layout: Layout = { a: { share: 0.5, base: 0.5 } };
    stepShares({ layout, key: 'a', nextKey: null, lineCount: 1, px: -200, unit: UNIT, spaceRight: 0 });
    expect(layout.a.share).toBeCloseTo(0.5 - (200 / UNIT));
    stepShares({ layout, key: 'a', nextKey: null, lineCount: 1, px: 900, unit: UNIT, spaceRight: 0 });
    expect(layout.a.share).toBeCloseTo(0.5);
  });
});

describe('freezeShares', () => {
  it('turns widths into shares that add up to 1 for a full line', () => {
    const layout = freezeShares({ a: 491, b: 491 }, 1000);
    expect(layout.a.share + layout.b.share).toBeCloseTo(1);
    expect(layout.a.base).toBe(layout.a.share);
  });
});

describe('addMissing', () => {
  it('gives a card that appeared later an equal share of a line', () => {
    const layout: Layout = { a: { share: 0.6, base: 0.6 } };
    addMissing(layout, ['a', 'b'], 2);
    expect(layout.b).toEqual({ share: 0.5, base: 0.5 });
    expect(layout.a.share).toBe(0.6);
  });
});

describe('parseLayout', () => {
  it('reads a stored layout and drops anything else', () => {
    expect(parseLayout(null)).toBeNull();
    expect(parseLayout('not json')).toBeNull();
    expect(parseLayout('3')).toBeNull();
    expect(parseLayout('{"a":{"share":"x","base":1}}')).toBeNull();
    expect(parseLayout('{"a":{"share":0.5,"base":0.5}}')).toEqual({ a: { share: 0.5, base: 0.5 } });
  });
});
