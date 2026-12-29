/* Dragging a queued step by its number (Ultra's reorderable in ui/steprow.js). Pointer events, not HTML5 drag and
   drop: a row is display:contents (no box to ghost), and drag and drop does not exist on touch. */

/** Which slot the pointer is over, as an INSERTION point (0..n). */
function slotAt(rects: DOMRect[], y: number): number {
  let index = 0;
  while ((index < rects.length) && (y > (rects[index].top + (rects[index].height / 2)))) {
    index += 1;
  }
  return index;
}

function markDrop(rows: Element[], slot: number): void {
  rows.forEach((row, index) => {
    for (const cell of row.children) {
      cell.classList.toggle('drop-before', index === slot);
      cell.classList.toggle('drop-after', (slot >= rows.length) && (index === (rows.length - 1)));
    }
  });
}

/** Starts a drag on the grip of `row`; `onMove(from, to)` reorders once it is dropped somewhere else. */
export function startDrag(event: PointerEvent, grip: HTMLElement, row: HTMLElement, onMove: (from: number, to: number) => void): void {
  if (event.button !== 0) {
    return;
  }
  event.preventDefault();
  // preventDefault costs the grip its focus, and focus is what makes the poll leave the card alone: without it a
  // poll mid-drag could rebuild the row and the drag would die before pointerup
  grip.focus();
  grip.setPointerCapture(event.pointerId);
  const rows = [...(row.parentElement?.querySelectorAll(':scope > .queue-row') ?? [])];
  const rects = rows.map((candidate) => (candidate.firstElementChild ?? candidate).getBoundingClientRect());
  const from = rows.indexOf(row);
  let slot = from;
  let done = false;
  row.classList.add('dragging');
  const onPointerMove = (moveEvent: PointerEvent): void => {
    slot = slotAt(rects, moveEvent.clientY);
    markDrop(rows, slot);
  };
  // lostpointercapture too, so a drag whose element goes away still cleans up; it also fires on every release,
  // after pointerup. Only pointerup drops the step.
  const end = (endEvent: PointerEvent): void => {
    if (done) {
      return;
    }
    done = true;
    grip.removeEventListener('pointermove', onPointerMove);
    grip.removeEventListener('pointerup', end);
    grip.removeEventListener('pointercancel', end);
    grip.removeEventListener('lostpointercapture', end);
    row.classList.remove('dragging');
    markDrop(rows, -1);
    // an insertion slot past its own position counts the row itself
    const to = slot > from ? slot - 1 : slot;
    if ((endEvent.type === 'pointerup') && (to !== from)) {
      onMove(from, to);
    }
  };
  grip.addEventListener('pointermove', onPointerMove);
  grip.addEventListener('pointerup', end);
  grip.addEventListener('pointercancel', end);
  grip.addEventListener('lostpointercapture', end);
}
