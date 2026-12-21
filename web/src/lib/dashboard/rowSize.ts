/* Dragging a row's bottom edge to resize that row (Ultra's ui/rowsize.js). One handle sizes every card of the row at
   once. The top row can only ADD height: dragging back up stops at its natural size and drops the override. The
   events row can also shrink, down to MIN_SHRINK_PX: its cards then scroll inside (styles/rowSize.css). Back near the
   natural height the override goes, and with it the scroll bars. Heights live in localStorage, per device; Reset
   layout in Game notes > Manage drops them all. */

import { isDesktop } from '../mobile/desktopQuery';
import { storageGet, storageRemove, storageSet } from '../storage';

export type RowKey = 'top' | 'events';

interface RowDef {
  property: string;
  sections: string[];
  /** the row can be made shorter than its contents */
  shrinks: boolean;
  /** on <html> while the row has an override: its cards fill its height (styles/rowSize.css). On the root, not on
      the sections, so it holds for sections that mount after the heights are restored. */
  sizedClass: string;
}

const KEY_PREFIX = 'ua_rowh_';
const NUDGE_PX = 12;
export const MIN_SHRINK_PX = 160;
// a drag that ends this close to the natural height means "as it was"
const SNAP_PX = 6;

const ROWS: Record<RowKey, RowDef> = {
  top: { property: '--row-top-h', sections: ['notesSection', 'clientsSection'], shrinks: false, sizedClass: 'row-sized-top' },
  events: { property: '--row-events-h', sections: ['eventsSection'], shrinks: true, sizedClass: 'row-sized-events' },
};

/** The height to apply for a wanted one, 0 for none. A row that cannot shrink drops it at or under the natural
    height; one that can keeps any height down to MIN_SHRINK_PX and drops it only near the natural height. */
export function resizedHeight(natural: number, wanted: number, shrinks = false): number {
  if (!shrinks) {
    return (wanted > natural) ? Math.round(wanted) : 0;
  }
  if (Math.abs(wanted - natural) <= SNAP_PX) {
    return 0;
  }
  return Math.round(Math.max(MIN_SHRINK_PX, wanted));
}

function height(row: RowDef): number {
  const heights = row.sections.map((id) => document.getElementById(id)?.offsetHeight ?? 0);
  return Math.max(0, ...heights);
}

function apply(row: RowDef, px: number): void {
  const root = document.documentElement;
  if (px > 0) {
    root.style.setProperty(row.property, `${px}px`);
  } else {
    root.style.removeProperty(row.property);
  }
  root.classList.toggle(row.sizedClass, px > 0);
}

/** What the row would be with no override, measured by taking it off for one synchronous read. */
function natural(row: RowDef): number {
  const current = parseInt(document.documentElement.style.getPropertyValue(row.property), 10);
  apply(row, 0);
  const measured = height(row);
  if (current > 0) {
    apply(row, current);
  }
  return measured;
}

function save(key: RowKey): void {
  const px = parseInt(document.documentElement.style.getPropertyValue(ROWS[key].property), 10);
  if (px > 0) {
    storageSet(KEY_PREFIX + key, String(px));
  } else {
    storageRemove(KEY_PREFIX + key);
  }
}

function resize(row: RowDef, wanted: number): void {
  apply(row, resizedHeight(natural(row), wanted, row.shrinks));
}

/** Puts the saved heights back. */
export function restoreRowHeights(): void {
  for (const key of Object.keys(ROWS) as RowKey[]) {
    const saved = parseInt(storageGet(KEY_PREFIX + key) ?? '', 10);
    if (saved > 0) {
      apply(ROWS[key], saved);
    }
  }
}

export function resetRowHeights(): void {
  for (const key of Object.keys(ROWS) as RowKey[]) {
    apply(ROWS[key], 0);
    save(key);
  }
}

export function beginRowDrag(key: RowKey, event: PointerEvent, grip: HTMLElement): void {
  if (!isDesktop() || (event.button !== 0)) {
    return;
  }
  const row = ROWS[key];
  event.preventDefault();
  grip.setPointerCapture(event.pointerId);
  const startY = event.clientY;
  const startHeight = height(row);
  const onMove = (moved: PointerEvent): void => resize(row, startHeight + moved.clientY - startY);
  const onUp = (): void => {
    grip.removeEventListener('pointermove', onMove);
    grip.removeEventListener('pointerup', onUp);
    grip.removeEventListener('pointercancel', onUp);
    save(key);
  };
  grip.addEventListener('pointermove', onMove);
  grip.addEventListener('pointerup', onUp);
  grip.addEventListener('pointercancel', onUp);
}

export function nudgeRow(key: RowKey, event: KeyboardEvent): void {
  if (!isDesktop()) {
    return;
  }
  const direction = (event.key === 'ArrowDown') ? 1 : ((event.key === 'ArrowUp') ? -1 : 0);
  if (direction === 0) {
    return;
  }
  event.preventDefault();
  resize(ROWS[key], height(ROWS[key]) + (direction * NUDGE_PX));
  save(key);
}
