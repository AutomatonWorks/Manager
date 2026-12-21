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

  it('stays below when it fits on neither side', () => {
    const place = placePopover({ top: 100, left: 500, width: 100, height: 600 }, POPOVER, VIEWPORT);
    expect(place.side).toBe('below');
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

  it('a phone narrower than the popover pins it to the left edge', () => {
    const place = placePopover({ top: 100, left: 100, width: 50, height: 30 }, POPOVER, { width: 320, height: 640 });
    expect(place.left).toBe(EDGE);
  });
});
