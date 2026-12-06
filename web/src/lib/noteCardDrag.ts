/* Dragging a note card by its title onto another card. Pointer events with capture, as the queue's drag
   (queueDrag.ts): the card stays in place, the card under the pointer shows a line on the side it would land on, and
   the drop reports (target, after). A press that moves less than DRAG_START_PX is a plain click. */

const DRAG_START_PX = 5;
const CARD_SELECTOR = '[data-testid="note-card"]';
const FULL_ROW_SHARE = 0.9;

interface DropSpot {
  card: HTMLElement;
  after: boolean;
  stacked: boolean;
}

function spotAt(x: number, y: number, dragged: HTMLElement): DropSpot | null {
  const card = document.elementFromPoint(x, y)?.closest<HTMLElement>(CARD_SELECTOR) ?? null;
  if ((card === null) || (card === dragged)) {
    return null;
  }
  const box = card.getBoundingClientRect();
  // a card as wide as the notes (one per row, or a phone): above or below; otherwise left or right of its middle
  const notesWidth = card.closest<HTMLElement>('#notes')?.clientWidth ?? 0;
  const stacked = box.width > (notesWidth * FULL_ROW_SHARE);
  const after = stacked ? (y > (box.top + (box.height / 2))) : (x > (box.left + (box.width / 2)));
  return { card, after, stacked };
}

function mark(spot: DropSpot | null, previous: DropSpot | null): void {
  previous?.card.classList.remove('drop-before', 'drop-after', 'drop-stacked');
  spot?.card.classList.add(spot.after ? 'drop-after' : 'drop-before');
  spot?.card.classList.toggle('drop-stacked', spot.stacked);
}

/** Starts a drag on `handle`, the title of `card`; `onDrop(targetKey, after)` runs when it lands on another card. */
export function startCardDrag(event: PointerEvent, handle: HTMLElement, card: HTMLElement,
  onDrop: (targetKey: string, after: boolean) => void): void {
  if (event.button !== 0) {
    return;
  }
  event.preventDefault();
  handle.setPointerCapture(event.pointerId);
  const startX = event.clientX;
  const startY = event.clientY;
  let dragging = false;
  let spot: DropSpot | null = null;
  let done = false;
  const onMove = (moveEvent: PointerEvent): void => {
    if (!dragging && (Math.hypot(moveEvent.clientX - startX, moveEvent.clientY - startY) < DRAG_START_PX)) {
      return;
    }
    dragging = true;
    card.classList.add('dragging');
    const next = spotAt(moveEvent.clientX, moveEvent.clientY, card);
    mark(next, spot);
    spot = next;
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
    mark(null, spot);
    const target = spot?.card.dataset.key;
    if ((endEvent.type === 'pointerup') && (spot !== null) && (target !== undefined)) {
      onDrop(target, spot.after);
    }
  };
  handle.addEventListener('pointermove', onMove);
  handle.addEventListener('pointerup', end);
  handle.addEventListener('pointercancel', end);
  handle.addEventListener('lostpointercapture', end);
}
