/* Where a tour popover goes next to the element it points at: below it when it fits, else above, centred on it and
   kept inside the viewport, with the arrow over the element's centre. */

export interface Box {
  top: number;
  left: number;
  width: number;
  height: number;
}

export interface Size {
  width: number;
  height: number;
}

export interface Placement {
  top: number;
  left: number;
  side: 'below' | 'above';
  /** the arrow's x inside the popover */
  arrowLeft: number;
}

/** the popover never comes closer than this to the viewport's edge */
export const EDGE = 16;
/** between the element and the popover, room for the arrow */
export const GAP = 12;
/** the arrow stays this far from the popover's corners */
const ARROW_INSET = 18;

function clamp(value: number, low: number, high: number): number {
  return Math.min(Math.max(value, low), high);
}

export function placePopover(target: Box, popover: Size, viewport: Size): Placement {
  const belowTop = target.top + target.height + GAP;
  const fitsBelow = (belowTop + popover.height + EDGE) <= viewport.height;
  const fitsAbove = (target.top - GAP - popover.height) >= EDGE;
  const side = (fitsBelow || !fitsAbove) ? 'below' : 'above';
  const top = (side === 'below') ? belowTop : (target.top - GAP - popover.height);
  const centre = target.left + (target.width / 2);
  const left = clamp(centre - (popover.width / 2), EDGE, Math.max(EDGE, viewport.width - popover.width - EDGE));
  const arrowLeft = clamp(centre - left, ARROW_INSET, popover.width - ARROW_INSET);
  return { top, left, side, arrowLeft };
}
