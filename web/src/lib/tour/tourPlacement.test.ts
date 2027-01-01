import { describe, expect, it } from 'vitest';
import { EDGE, GAP, placePopover } from './tourPlacement';

const VIEWPORT = { width: 1200, height: 800 };
const POPOVER = { width: 300, height: 160 };

describe('placePopover', () => {
  it('goes below the element, centred on it, with the arrow in the middle', () => {
    const place = placePopover({ top: 100, left: 500, width: 100, height: 30 }, POPOVER, VIEWPORT);
    expect(place).toEqual({ top: 100 + 30 + GAP, left: 400, side: 'below', arrowLeft: 150 });
  });

  it('goes above when there is no room below', () => {
    const place = placePopover({ top: 700, left: 500, width: 100, height: 30 }, POPOVER, VIEWPORT);
    expect(place.side).toBe('above');
    expect(place.top).toBe(700 - GAP - 160);
  });

  it('covers the element, without an arrow, when it fits on neither side', () => {
    const place = placePopover({ top: 100, left: 500, width: 100, height: 600 }, POPOVER, VIEWPORT);
    expect(place).toEqual({ top: VIEWPORT.height - 160 - EDGE, left: 400, side: 'below', arrowLeft: null });
  });

  it('waits at the edge an element scrolled out through, still pointing at it', () => {
    const above = placePopover({ top: -500, left: 500, width: 100, height: 30 }, POPOVER, VIEWPORT);
    expect(above).toEqual({ top: EDGE, left: 400, side: 'below', arrowLeft: 150 });
    const below = placePopover({ top: 2000, left: 500, width: 100, height: 30 }, POPOVER, VIEWPORT);
    expect(below).toEqual({ top: VIEWPORT.height - 160 - EDGE, left: 400, side: 'above', arrowLeft: 150 });
  });

  it('keeps inside the viewport, the arrow still over the element', () => {
    const atRight = placePopover({ top: 100, left: 1100, width: 40, height: 30 }, POPOVER, VIEWPORT);
    expect(atRight.left).toBe(VIEWPORT.width - 300 - EDGE);
    expect(atRight.arrowLeft).toBe(1120 - atRight.left);
    const atLeft = placePopover({ top: 100, left: 0, width: 20, height: 30 }, POPOVER, VIEWPORT);
    expect(atLeft.left).toBe(EDGE);
    // never into the popover's rounded corner
    expect(atLeft.arrowLeft).toBe(18);
  });

  it('stays below what covers the top of the viewport', () => {
    const above = placePopover({ top: -500, left: 500, width: 100, height: 30 }, POPOVER, VIEWPORT, 200);
    expect(above.top).toBe(200 + EDGE);
    // room above without the cover, none with it
    const target = { top: 700, left: 500, width: 100, height: 30 };
    expect(placePopover(target, POPOVER, VIEWPORT).side).toBe('above');
    expect(placePopover(target, POPOVER, VIEWPORT, 560).side).toBe('below');
  });

  it('a phone narrower than the popover pins it to the left edge', () => {
    const place = placePopover({ top: 100, left: 100, width: 50, height: 30 }, POPOVER, { width: 320, height: 640 });
    expect(place.left).toBe(EDGE);
  });
});
