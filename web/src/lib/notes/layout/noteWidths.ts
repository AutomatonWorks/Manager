/* The width grips' arithmetic (Ultra's ui/notewidth.js step()). A card's width is a share of the notes' width:
   width = share * (notes + GAP) - GAP, so a full line's shares add up to 1. `base` is the share a card started
   from, which a card alone on its line may not grow past. */

export const MIN_CARD_PX = 220; // the floor of .note-row > .card in notes.css
export const GAP_PX = 18; // the #notes / .note-row gap

export interface ShareEntry {
  share: number;
  base: number;
}

export type Layout = Record<string, ShareEntry>;

export interface StepRequest {
  layout: Layout;
  key: string;
  /** the card after it on the same line, null for the last one */
  nextKey: string | null;
  /** how many cards are on this card's line */
  lineCount: number;
  /** wanted movement of the card's right edge */
  px: number;
  /** the notes' width + GAP */
  unit: number;
  /** px between the card's right edge and the notes' right edge */
  spaceRight: number;
}

/** Moves the card's right edge by up to `px` and returns how far it actually went. With a card after it on the
    line the two trade width; on the last card of a line it only shrinks or regrows that card. */
export function stepShares(request: StepRequest): number {
  const { layout, key, nextKey, lineCount, px, unit, spaceRight } = request;
  const floor = (MIN_CARD_PX + GAP_PX) / unit;
  const me = layout[key];
  me.share = Math.max(me.share, floor);
  let room: number;
  let other: ShareEntry | null = null;
  if (nextKey !== null) {
    other = layout[nextKey];
    other.share = Math.max(other.share, floor);
    room = other.share - floor;
  } else if (lineCount === 1) {
    // alone on its line: never past where it started
    room = Math.max(0, me.base - me.share);
  } else {
    // stop half a pixel short: a line filled to the last pixel can round onto two
    room = Math.max(0, (spaceRight - 0.5) / unit);
  }
  const moved = Math.min(room, Math.max(floor - me.share, px / unit));
  me.share += moved;
  if (other !== null) {
    other.share -= moved;
  }
  return moved * unit;
}

/** Every card's share of the notes' width, from the widths it has now (the first drag freezes them). */
export function freezeShares(widths: Record<string, number>, notesWidth: number): Layout {
  const unit = notesWidth + GAP_PX;
  const layout: Layout = {};
  for (const [key, width] of Object.entries(widths)) {
    const share = (width + GAP_PX) / unit;
    layout[key] = { share, base: share };
  }
  return layout;
}

/** Cards that appeared after the layout was frozen have no entry yet: an equal share of a line. */
export function addMissing(layout: Layout, keys: string[], cols: number): void {
  for (const key of keys) {
    if (!(key in layout)) {
      const share = 1 / cols;
      layout[key] = { share, base: share };
    }
  }
}

/** Reads a stored layout; anything that is not a share map is dropped. */
export function parseLayout(stored: string | null): Layout | null {
  if (stored === null) {
    return null;
  }
  try {
    const value: unknown = JSON.parse(stored);
    if ((typeof value !== 'object') || (value === null)) {
      return null;
    }
    const entries = Object.values(value as Record<string, { share?: unknown; base?: unknown }>);
    const valid = entries.every((entry) => (typeof entry?.share === 'number') && (typeof entry?.base === 'number'));
    return valid ? (value as Layout) : null;
  } catch {
    return null;
  }
}
