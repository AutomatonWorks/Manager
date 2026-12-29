import { describe, expect, it, vi } from 'vitest';
import { startDrag } from './queueDrag';

class FakeGrip extends EventTarget {
  focus = vi.fn();
  setPointerCapture = vi.fn();
}

function pointer(type: string, clientY = 0): PointerEvent {
  return Object.assign(new Event(type), { clientY, button: 0, pointerId: 1 }) as unknown as PointerEvent;
}

/** Drags the first of three 10px rows below the last one, then ends the drag with these events. */
function dragDown(...ends: string[]): ReturnType<typeof vi.fn> {
  const rows = [0, 1, 2].map((index) => ({
    children: [],
    firstElementChild: null,
    parentElement: null as unknown,
    classList: { add: vi.fn(), remove: vi.fn() },
    getBoundingClientRect: () => ({ top: index * 10, height: 10 }),
  }));
  rows[0].parentElement = { querySelectorAll: () => rows };
  const grip = new FakeGrip();
  const onMove = vi.fn();
  startDrag(pointer('pointerdown'), grip as unknown as HTMLElement, rows[0] as unknown as HTMLElement, onMove);
  grip.dispatchEvent(pointer('pointermove', 100));
  for (const type of ends) {
    grip.dispatchEvent(pointer(type));
  }
  expect(rows[0].classList.remove).toHaveBeenCalledWith('dragging');
  return onMove;
}

describe('startDrag', () => {
  it('moves the step once when it is dropped', () => {
    expect(dragDown('pointerup', 'lostpointercapture').mock.calls).toEqual([[0, 2]]);
  });

  it('moves nothing when the drag is cancelled or loses the pointer', () => {
    expect(dragDown('pointercancel', 'lostpointercapture')).not.toHaveBeenCalled();
    expect(dragDown('lostpointercapture')).not.toHaveBeenCalled();
  });
});
