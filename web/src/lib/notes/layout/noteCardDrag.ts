/* Dragging a note card by its title onto another card (lib/motion/dragReorder.ts): the drop reports the key of the card
   whose place it takes. */

import { startReorder } from '../../motion/dragReorder';
import { makeRoom, targetAt } from './noteCardSlots';

const LIFT_SCALE = 1.02;

/** Starts a drag on `handle`, the title of `card`, among the cards in `box`. */
export function startCardDrag(event: PointerEvent, handle: HTMLElement, card: HTMLElement, box: HTMLElement,
  onDrop: (targetKey: string) => void): void {
  startReorder(event, handle, card, {
    box,
    selector: '[data-testid="note-card"]',
    follow: (_boxes, _dragged, by) => `translate(${by.x}px, ${by.y}px) scale(${LIFT_SCALE})`,
    targetAt,
    makeRoom,
  }, onDrop);
}
