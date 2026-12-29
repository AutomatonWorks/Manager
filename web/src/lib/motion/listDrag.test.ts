import { describe, expect, it, vi } from 'vitest';
import type { ItemBox } from './dragReorder';
import { followInList, restack, rowAt, startListDrag } from './listDrag';

vi.mock('./transitions', () => ({ motionMs: () => 0 }));

class FakeGrip extends EventTarget {
  focus = vi.fn();
  setPointerCapture = vi.fn();

  constructor(private row: unknown) {
    super();
  }

  closest(): unknown {
    return this.row;
  }
}

function pointer(type: string, clientY = 0): PointerEvent {
  return Object.assign(new Event(type), { clientX: 0, clientY, button: 0, pointerId: 1 }) as unknown as PointerEvent;
}

function box(key: string, top: number, height: number): ItemBox {
  return { key, left: 0, top, width: 100, height };
}

const LIST = [box('a', 0, 10), box('b', 10, 30), box('c', 40, 10)];

/** Drags the first of three 10px rows to `y`, then ends the drag with these events. */
function dragTo(y: number, ...ends: string[]): ReturnType<typeof vi.fn> {
  const classes = [0, 1, 2].map(() => new Set<string>());
  const list = { querySelectorAll: () => rows, getBoundingClientRect: () => ({ top: 0 }) };
  const rows = classes.map((names, index) => ({
    dataset: { key: `row${index}` },
    style: { transform: '' },
    parentElement: list,
    classList: { add: (name: string) => names.add(name), remove: (...gone: string[]) => gone.forEach((name) => names.delete(name)) },
    getBoundingClientRect: () => ({ left: 0, top: index * 10, width: 100, height: 10 }),
    animate: vi.fn(),
    scrollIntoView: vi.fn(),
  }));
  const grip = new FakeGrip(rows[0]);
  const onMove = vi.fn();
  startListDrag(pointer('pointerdown'), grip as unknown as HTMLElement, onMove);
  grip.dispatchEvent(pointer('pointermove', y));
  for (const type of ends) {
    grip.dispatchEvent(pointer(type));
  }
  return onMove;
}

describe('startListDrag', () => {
  it('moves the row once when it is dropped', () => {
    expect(dragTo(100, 'pointerup', 'lostpointercapture').mock.calls).toEqual([[0, 2]]);
  });

  it('moves nothing when the drag is cancelled or loses the pointer', () => {
    expect(dragTo(100, 'pointercancel', 'lostpointercapture')).not.toHaveBeenCalled();
    expect(dragTo(100, 'lostpointercapture')).not.toHaveBeenCalled();
  });

  it('moves nothing on a press that hardly moves', () => {
    expect(dragTo(3, 'pointerup')).not.toHaveBeenCalled();
  });
});

describe('the rows while one is dragged', () => {
  it('names the row at the pointer, and the end ones past the ends', () => {
    expect(rowAt(LIST, 'a', 20)).toBe('b');
    expect(rowAt(LIST, 'a', 5)).toBeNull();
    expect(rowAt(LIST, 'a', 500)).toBe('c');
    expect(rowAt(LIST, 'c', -500)).toBe('a');
  });

  it('stacks rows of different heights without a gap', () => {
    const offsets = restack(LIST, 'a', 'b');
    expect([...offsets]).toEqual([['b', { x: 0, y: -10 }], ['a', { x: 0, y: 30 }], ['c', { x: 0, y: 0 }]]);
    expect([...restack(LIST, 'a', null).values()].every((offset) => offset.y === 0)).toBe(true);
  });

  it('keeps the dragged row inside the list', () => {
    expect(followInList(LIST, 'b', { x: 50, y: 500 })).toBe('translateY(10px)');
    expect(followInList(LIST, 'b', { x: 0, y: -500 })).toBe('translateY(-10px)');
    expect(followInList(LIST, 'b', { x: 0, y: 4 })).toBe('translateY(4px)');
  });
});
