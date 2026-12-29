/* Dragging one item of a list to another place: it follows the pointer, the others make room for it, and the drop slides
   everything to where it now belongs. Pointer events with capture, not HTML5 drag and drop, which does not exist on
   touch. A press that moves less than DRAG_START_PX is a plain click. The looks are the list's own: .dragging on the
   item, .making-room on the others. */

import { tick } from 'svelte';
import { motionMs } from './transitions';

const DRAG_START_PX = 5;
const SETTLE_MS = 180;

export interface ItemBox {
  key: string;
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface Offset {
  x: number;
  y: number;
}

export interface ReorderList {
  box: HTMLElement;
  /** matches the items in `box`; each carries its key in data-key */
  selector: string;
  /** the dragged item's transform, for how far the pointer has gone */
  follow: (boxes: ItemBox[], dragged: string, by: Offset) => string;
  /** the key of the item whose place the pointer is over, or null for the dragged one's own */
  targetAt: (boxes: ItemBox[], dragged: string, x: number, y: number, current: string | null) => string | null;
  /** how far each item moves for `dragged` to take the place of `target` */
  makeRoom: (boxes: ItemBox[], dragged: string, target: string | null) => Map<string, Offset>;
  /** the pane around the list scrolls along with the dragged item */
  scrolls?: boolean;
}

type ListItems = Pick<ReorderList, 'box' | 'selector'>;

function itemsIn({ box, selector }: ListItems): HTMLElement[] {
  return [...box.querySelectorAll<HTMLElement>(selector)];
}

function keyOf(item: HTMLElement): string {
  return item.dataset.key ?? '';
}

function boxesOf(items: HTMLElement[]): ItemBox[] {
  return items.map((item) => {
    const { left, top, width, height } = item.getBoundingClientRect();
    return { key: keyOf(item), left, top, width, height };
  });
}

/** Runs `change` (the new order, or nothing) and slides every item from where it was drawn to where it now belongs,
    `lifted` over the rest. */
export async function slideItems(list: ListItems, lifted: string, change: () => void): Promise<void> {
  const drawn = new Map(boxesOf(itemsIn(list)).map((item) => [item.key, item]));
  change();
  await tick();
  const items = itemsIn(list);
  for (const item of items) {
    item.classList.remove('dragging', 'making-room');
    item.style.transform = '';
  }
  for (const item of items) {
    const from = drawn.get(keyOf(item));
    const to = item.getBoundingClientRect();
    if ((from === undefined) || ((from.left === to.left) && (from.top === to.top))) {
      continue;
    }
    const zIndex = (from.key === lifted) ? 3 : 0;
    item.animate(
      [{ transform: `translate(${from.left - to.left}px, ${from.top - to.top}px)`, zIndex }, { transform: 'none', zIndex }],
      { duration: motionMs(SETTLE_MS), easing: 'ease-out' },
    );
  }
}

/** Starts a drag of `item` by its `handle`; `onDrop(targetKey)` runs when it lands on another item's place. */
export function startReorder(event: PointerEvent, handle: HTMLElement, item: HTMLElement, list: ReorderList,
  onDrop: (targetKey: string) => void): void {
  if (event.button !== 0) {
    return;
  }
  event.preventDefault();
  handle.setPointerCapture(event.pointerId);
  const dragged = keyOf(item);
  const startX = event.clientX;
  const startY = event.clientY;
  // the list's own top, so a scroll of the page or of a pane around the list counts as movement
  const startTop = list.box.getBoundingClientRect().top;
  let boxes: ItemBox[] | null = null;
  let target: string | null = null;
  let done = false;

  const makeWay = (places: ItemBox[]): void => {
    const offsets = list.makeRoom(places, dragged, target);
    for (const other of itemsIn(list)) {
      const offset = offsets.get(keyOf(other));
      if ((offset !== undefined) && (other !== item)) {
        other.classList.add('making-room');
        other.style.transform = `translate(${offset.x}px, ${offset.y}px)`;
      }
    }
  };
  const heightInList = (clientY: number): number => clientY + (startTop - list.box.getBoundingClientRect().top);
  const onMove = (moveEvent: PointerEvent): void => {
    const x = moveEvent.clientX;
    let y = heightInList(moveEvent.clientY);
    if (boxes === null) {
      if (Math.hypot(x - startX, y - startY) < DRAG_START_PX) {
        return;
      }
      boxes = boxesOf(itemsIn(list));
      item.classList.add('dragging');
    }
    item.style.transform = list.follow(boxes, dragged, { x: x - startX, y: y - startY });
    if (list.scrolls) {
      item.scrollIntoView({ block: 'nearest' });
      y = heightInList(moveEvent.clientY);
      item.style.transform = list.follow(boxes, dragged, { x: x - startX, y: y - startY });
    }
    const next = list.targetAt(boxes, dragged, x, y, target);
    if (next !== target) {
      target = next;
      makeWay(boxes);
    }
  };
  // lostpointercapture too, so a drag whose element goes away still cleans up; it also fires on every release, after
  // pointerup. Only pointerup drops the item.
  const end = (endEvent: PointerEvent): void => {
    if (done) {
      return;
    }
    done = true;
    handle.removeEventListener('pointermove', onMove);
    handle.removeEventListener('pointerup', end);
    handle.removeEventListener('pointercancel', end);
    handle.removeEventListener('lostpointercapture', end);
    if (boxes === null) {
      return;
    }
    const landed = (endEvent.type === 'pointerup') ? target : null;
    void slideItems(list, dragged, () => {
      if (landed !== null) {
        onDrop(landed);
      }
    });
  };
  handle.addEventListener('pointermove', onMove);
  handle.addEventListener('pointerup', end);
  handle.addEventListener('pointercancel', end);
  handle.addEventListener('lostpointercapture', end);
}
