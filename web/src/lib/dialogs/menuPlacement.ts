/* Where a dropdown's menu opens and how tall it may be, and how far its list scrolls to show a row. */

/** between the button and its menu, as in Dropdown.svelte's CSS */
const GAP = 4;
const EDGE = 8;
const MIN_HEIGHT = 120;

export interface MenuPlacement {
  above: boolean;
  /** the height to scroll within, or null when the whole menu fits */
  maxHeight: number | null;
}

/** Below the button, unless the menu does not fit there and there is more room above. */
export function placeMenu(button: { top: number; bottom: number }, viewHeight: number, menuHeight: number): MenuPlacement {
  const roomBelow = viewHeight - button.bottom - GAP - EDGE;
  const roomAbove = button.top - GAP - EDGE;
  const above = (menuHeight > roomBelow) && (roomAbove > roomBelow);
  const room = Math.min(above ? roomAbove : roomBelow, viewHeight - (2 * EDGE));
  const maxHeight = Math.max(MIN_HEIGHT, Math.floor(room));
  return { above, maxHeight: (menuHeight > maxHeight) ? maxHeight : null };
}

/** The scroll position that shows a row, moving as little as possible. `pinned` is the height that stays on top. */
export function scrollToRow(row: { top: number; height: number }, view: { scrollTop: number; height: number; pinned: number }): number {
  const highest = row.top - view.pinned;
  const lowest = (row.top + row.height) - view.height;
  if (view.scrollTop > highest) {
    return highest;
  }
  return Math.max(view.scrollTop, lowest);
}
