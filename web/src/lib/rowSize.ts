/* Dragging a row's bottom edge to give that row more height (Ultra's ui/rowsize.js). One handle grows every
   card of the row at once. It can only ADD height: dragging back up stops at the row's natural size and drops
   the override, so the row follows its contents again. Heights live in localStorage, per device. */

import { isDesktop } from './desktopQuery';
import { storageGet, storageRemove, storageSet } from './storage';

export type RowKey = 'top' | 'events' | 'banners';

interface RowDef {
  property: string;
  sections: string[];
}

const KEY_PREFIX = 'ua_rowh_';
const NUDGE_PX = 12;

const ROWS: Record<RowKey, RowDef> = {
  top: { property: '--row-top-h', sections: ['notesSection', 'clientsSection'] },
  events: { property: '--row-events-h', sections: ['eventsSection'] },
  banners: { property: '--row-banners-h', sections: ['bannersSection'] },
};

/** The height to apply for a wanted one: nothing at or under the natural height. */
export function resizedHeight(natural: number, wanted: number): number {
  return (wanted > natural) ? Math.round(wanted) : 0;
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
}

/** What the row would be with no override, measured by taking it off for one synchronous read. */
function natural(row: RowDef): number {
  const root = document.documentElement;
  const current = root.style.getPropertyValue(row.property);
  root.style.removeProperty(row.property);
  const measured = height(row);
  if (current !== '') {
    root.style.setProperty(row.property, current);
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
  apply(row, resizedHeight(natural(row), wanted));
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
