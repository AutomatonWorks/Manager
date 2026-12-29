/* Dragging a row of a list by its handle, like a note card (dragReorder.ts) but only up and down, within the list: the
   pane around it scrolls, and a row pulled past its edge would stretch it. A row carries its key in data-key and the
   class drag-row (styles/controls.css). */

import { slideItems, startReorder, type ItemBox, type Offset } from './dragReorder';

// a removed row can stay, inert, until it has closed
const ROW_SELECTOR = ':scope > [data-key]:not([inert])';

function clamp(value: number, low: number, high: number): number {
  return Math.min(high, Math.max(low, value));
}

function bottomOf(box: ItemBox): number {
  return box.top + box.height;
}

export function followInList(boxes: ItemBox[], dragged: string, by: Offset): string {
  const own = boxes.find((box) => box.key === dragged) as ItemBox;
  const last = boxes[boxes.length - 1];
  return `translateY(${clamp(by.y, boxes[0].top - own.top, bottomOf(last) - bottomOf(own))}px)`;
}

/** The row at the pointer's height, wherever it is sideways; past either end, the first or the last. */
export function rowAt(boxes: ItemBox[], dragged: string, y: number): string | null {
  const over = boxes.find((box) => y < bottomOf(box)) ?? boxes[boxes.length - 1];
  return (over.key === dragged) ? null : over.key;
}

/** Rows differ in height, so the list is stacked again from its top. */
export function restack(boxes: ItemBox[], dragged: string, target: string | null): Map<string, Offset> {
  const order = boxes.slice();
  if (target !== null) {
    const from = boxes.findIndex((box) => box.key === dragged);
    const to = boxes.findIndex((box) => box.key === target);
    order.splice(to, 0, order.splice(from, 1)[0]);
  }
  const offsets = new Map<string, Offset>();
  let top = boxes[0].top;
  for (const box of order) {
    offsets.set(box.key, { x: 0, y: top - box.top });
    top += box.height;
  }
  return offsets;
}

function keysIn(box: HTMLElement): (string | undefined)[] {
  return [...box.querySelectorAll<HTMLElement>(ROW_SELECTOR)].map((row) => row.dataset.key);
}

function rowOf(element: HTMLElement): HTMLElement {
  return element.closest('[data-key]') as HTMLElement;
}

/** Starts a drag of the row `handle` is in; `onMove(from, to)` reorders once it is dropped somewhere else. */
export function startListDrag(event: PointerEvent, handle: HTMLElement, onMove: (from: number, to: number) => void): void {
  const row = rowOf(handle);
  const box = row.parentElement as HTMLElement;
  startReorder(event, handle, row, {
    box,
    selector: ROW_SELECTOR,
    follow: followInList,
    targetAt: (boxes, dragged, _x, y) => rowAt(boxes, dragged, y),
    makeRoom: restack,
    scrolls: true,
  }, (targetKey) => {
    const keys = keysIn(box);
    onMove(keys.indexOf(row.dataset.key), keys.indexOf(targetKey));
  });
  // the press gives the handle no focus of its own, and focus is what makes the poll leave a client's card alone:
  // without it a poll mid-drag could rebuild the row and the drag would die before pointerup
  handle.focus();
}

/** Slides the rows to the order `change` leaves, for a move made from inside one of them without dragging it. */
export function slideList(inside: HTMLElement, change: () => void): void {
  const row = rowOf(inside);
  void slideItems({ box: row.parentElement as HTMLElement, selector: ROW_SELECTOR }, row.dataset.key ?? '', change);
}
