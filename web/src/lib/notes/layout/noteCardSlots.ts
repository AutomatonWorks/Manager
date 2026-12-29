/* Where the note cards go while one of them is dragged. The places are the boxes the cards had when the drag began, so
   cards moving out of the way never change which place the pointer is over. */

import { moveCard } from './noteOrder';

export interface CardBox {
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

const SAME_ROW_PX = 2;

function rowsOf(boxes: CardBox[]): CardBox[][] {
  const rows: CardBox[][] = [];
  for (const box of boxes) {
    const row = rows.at(-1);
    if ((row !== undefined) && (Math.abs(row[0].top - box.top) < SAME_ROW_PX)) {
      row.push(box);
    } else {
      rows.push([box]);
    }
  }
  return rows;
}

function holds(box: CardBox, x: number, y: number): boolean {
  return (x >= box.left) && (x <= (box.left + box.width)) && (y >= box.top) && (y <= (box.top + box.height));
}

/** The key of the card whose place the pointer is over. In a gap between places it stays on `current`; over the
    dragged card's own place, or away from the cards, it is null. */
export function targetAt(boxes: CardBox[], dragged: string, x: number, y: number, current: string | null): string | null {
  const over = boxes.find((box) => holds(box, x, y));
  if (over !== undefined) {
    return (over.key === dragged) ? null : over.key;
  }
  const inside = boxes.some((box) => (x >= box.left) && (x <= (box.left + box.width)))
    || boxes.some((box) => (y >= box.top) && (y <= (box.top + box.height)));
  const left = Math.min(...boxes.map((box) => box.left));
  const right = Math.max(...boxes.map((box) => box.left + box.width));
  const top = Math.min(...boxes.map((box) => box.top));
  const bottom = Math.max(...boxes.map((box) => box.top + box.height));
  const between = (x >= left) && (x <= right) && (y >= top) && (y <= bottom);
  return (inside && between) ? current : null;
}

/** How far each card has to move for `dragged` to take the place of `target`. Every card keeps its own width, so a row
    is laid out again from its left edge. */
export function makeRoom(boxes: CardBox[], dragged: string, target: string | null): Map<string, Offset> {
  const keys = boxes.map((box) => box.key);
  const order = (target === null) ? keys : moveCard(keys, dragged, target);
  const byKey = new Map(boxes.map((box) => [box.key, box]));
  const offsets = new Map<string, Offset>();
  let next = 0;
  for (const row of rowsOf(boxes)) {
    const gap = (row.length > 1) ? (row[1].left - (row[0].left + row[0].width)) : 0;
    let left = row[0].left;
    for (const key of order.slice(next, next + row.length)) {
      const box = byKey.get(key) as CardBox;
      offsets.set(key, { x: left - box.left, y: row[0].top - box.top });
      left += box.width + gap;
    }
    next += row.length;
  }
  return offsets;
}
