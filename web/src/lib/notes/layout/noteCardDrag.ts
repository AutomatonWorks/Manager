/* Dragging a note card by its title onto another card. Pointer events with capture, as the queue's drag
   (queueDrag.ts): the card follows the pointer, the others make room for it, and the drop reports the key of the card
   whose place it takes. A press that moves less than DRAG_START_PX is a plain click. */

import { tick } from 'svelte';
import { motionMs } from '../../motion/transitions';
import { makeRoom, targetAt, type CardBox } from './noteCardSlots';

const DRAG_START_PX = 5;
const SETTLE_MS = 180;
const LIFT_SCALE = 1.02;
const CARD_SELECTOR = '[data-testid="note-card"]';

function cardsIn(box: HTMLElement): HTMLElement[] {
  return [...box.querySelectorAll<HTMLElement>(CARD_SELECTOR)];
}

function keyOf(card: HTMLElement): string {
  return card.dataset.key ?? '';
}

function boxesOf(cards: HTMLElement[]): CardBox[] {
  return cards.map((card) => {
    const { left, top, width, height } = card.getBoundingClientRect();
    return { key: keyOf(card), left, top, width, height };
  });
}

/** Runs `change` (the new order, or nothing) and slides every card from where it was drawn to where it now belongs. */
async function settle(box: HTMLElement, dragged: string, change: () => void): Promise<void> {
  const drawn = new Map(boxesOf(cardsIn(box)).map((card) => [card.key, card]));
  change();
  await tick();
  const cards = cardsIn(box);
  for (const card of cards) {
    card.classList.remove('dragging', 'making-room');
    card.style.transform = '';
  }
  for (const card of cards) {
    const from = drawn.get(keyOf(card));
    const to = card.getBoundingClientRect();
    if ((from === undefined) || ((from.left === to.left) && (from.top === to.top))) {
      continue;
    }
    const zIndex = (from.key === dragged) ? 3 : 0;
    card.animate(
      [{ transform: `translate(${from.left - to.left}px, ${from.top - to.top}px)`, zIndex }, { transform: 'none', zIndex }],
      { duration: motionMs(SETTLE_MS), easing: 'ease-out' },
    );
  }
}

/** Starts a drag on `handle`, the title of `card`, among the cards in `box`; `onDrop(targetKey)` runs when it lands on
    another card's place. */
export function startCardDrag(event: PointerEvent, handle: HTMLElement, card: HTMLElement, box: HTMLElement,
  onDrop: (targetKey: string) => void): void {
  if (event.button !== 0) {
    return;
  }
  event.preventDefault();
  handle.setPointerCapture(event.pointerId);
  const dragged = keyOf(card);
  const startX = event.clientX;
  const startY = event.clientY;
  const startScroll = window.scrollY;
  let boxes: CardBox[] | null = null;
  let target: string | null = null;
  let done = false;

  const makeWay = (places: CardBox[]): void => {
    const offsets = makeRoom(places, dragged, target);
    for (const other of cardsIn(box)) {
      const offset = offsets.get(keyOf(other));
      if ((offset !== undefined) && (other !== card)) {
        other.classList.add('making-room');
        other.style.transform = `translate(${offset.x}px, ${offset.y}px)`;
      }
    }
  };
  const onMove = (moveEvent: PointerEvent): void => {
    const x = moveEvent.clientX;
    const y = moveEvent.clientY + (window.scrollY - startScroll);
    if (boxes === null) {
      if (Math.hypot(x - startX, y - startY) < DRAG_START_PX) {
        return;
      }
      boxes = boxesOf(cardsIn(box));
      card.classList.add('dragging');
    }
    card.style.transform = `translate(${x - startX}px, ${y - startY}px) scale(${LIFT_SCALE})`;
    const next = targetAt(boxes, dragged, x, y, target);
    if (next !== target) {
      target = next;
      makeWay(boxes);
    }
  };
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
    void settle(box, dragged, () => {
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
