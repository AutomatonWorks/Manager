/* Dragging a note card by its title onto another card. Pointer events with capture, as the queue's drag
   (queueDrag.ts): the card stays in place, the card under the pointer is outlined, and the drop reports that card's
   key. A press that moves less than DRAG_START_PX is a plain click. */

const DRAG_START_PX = 5;
const CARD_SELECTOR = '[data-testid="note-card"]';

function targetAt(x: number, y: number, dragged: HTMLElement): HTMLElement | null {
  const card = document.elementFromPoint(x, y)?.closest<HTMLElement>(CARD_SELECTOR) ?? null;
  if (card === dragged) {
    return null;
  }
  return card;
}

function mark(target: HTMLElement | null, previous: HTMLElement | null): void {
  previous?.classList.remove('drop-target');
  target?.classList.add('drop-target');
}

/** Starts a drag on `handle`, the title of `card`; `onDrop(targetKey)` runs when it lands on another card. */
export function startCardDrag(event: PointerEvent, handle: HTMLElement, card: HTMLElement,
  onDrop: (targetKey: string) => void): void {
  if (event.button !== 0) {
    return;
  }
  event.preventDefault();
  handle.setPointerCapture(event.pointerId);
  const startX = event.clientX;
  const startY = event.clientY;
  let dragging = false;
  let target: HTMLElement | null = null;
  let done = false;
  const onMove = (moveEvent: PointerEvent): void => {
    if (!dragging && (Math.hypot(moveEvent.clientX - startX, moveEvent.clientY - startY) < DRAG_START_PX)) {
      return;
    }
    dragging = true;
    card.classList.add('dragging');
    const next = targetAt(moveEvent.clientX, moveEvent.clientY, card);
    mark(next, target);
    target = next;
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
    card.classList.remove('dragging');
    mark(null, target);
    const targetKey = target?.dataset.key;
    if ((endEvent.type === 'pointerup') && (targetKey !== undefined)) {
      onDrop(targetKey);
    }
  };
  handle.addEventListener('pointermove', onMove);
  handle.addEventListener('pointerup', end);
  handle.addEventListener('pointercancel', end);
  handle.addEventListener('lostpointercapture', end);
}
