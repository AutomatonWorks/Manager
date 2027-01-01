import { describe, expect, it } from 'vitest';
import { placeMenu, scrollToRow } from './menuPlacement';

describe('the dropdown menu placement', () => {
  it('opens below at its own height when it fits', () => {
    expect(placeMenu({ top: 100, bottom: 136 }, 800, 300)).toEqual({ above: false, maxHeight: null });
  });

  it('is limited to the room below when that is the larger side', () => {
    expect(placeMenu({ top: 100, bottom: 136 }, 600, 900)).toEqual({ above: false, maxHeight: 452 });
  });

  it('opens above when it does not fit below and there is more room there', () => {
    expect(placeMenu({ top: 600, bottom: 636 }, 800, 300)).toEqual({ above: true, maxHeight: null });
    expect(placeMenu({ top: 600, bottom: 636 }, 800, 900)).toEqual({ above: true, maxHeight: 588 });
  });

  it('never exceeds the screen once the button has scrolled away', () => {
    expect(placeMenu({ top: -500, bottom: -464 }, 600, 900)).toEqual({ above: false, maxHeight: 584 });
  });

  it('keeps a usable height on a very short screen', () => {
    expect(placeMenu({ top: 60, bottom: 96 }, 180, 900)).toEqual({ above: false, maxHeight: 120 });
  });
});

describe('scrolling to the highlighted row', () => {
  const view = { scrollTop: 100, height: 200, pinned: 50 };

  it('stays put while the row is in view', () => {
    expect(scrollToRow({ top: 160, height: 40 }, view)).toBe(100);
  });

  it('brings up a row hidden below', () => {
    expect(scrollToRow({ top: 290, height: 40 }, view)).toBe(130);
  });

  it('brings down a row hidden behind the pinned one', () => {
    expect(scrollToRow({ top: 120, height: 40 }, view)).toBe(70);
  });
});
