import { describe, expect, it } from 'vitest';
import { moveHighlight } from './dropdown';

describe('the dropdown keyboard', () => {
  it('moves within the list and stops at its ends', () => {
    expect(moveHighlight('ArrowDown', 0, 3)).toBe(1);
    expect(moveHighlight('ArrowDown', 2, 3)).toBe(2);
    expect(moveHighlight('ArrowUp', 0, 3)).toBe(0);
    expect(moveHighlight('Home', 2, 3)).toBe(0);
    expect(moveHighlight('End', 0, 3)).toBe(2);
  });

  it('leaves other keys and an empty list alone', () => {
    expect(moveHighlight('a', 0, 3)).toBeNull();
    expect(moveHighlight('ArrowDown', 0, 0)).toBeNull();
  });
});
