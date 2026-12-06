import { describe, expect, it } from 'vitest';
import { MIN_SHRINK_PX, resizedHeight } from './rowSize';

describe('resizedHeight', () => {
  it('drops the override at or under the natural height', () => {
    expect(resizedHeight(400, 400)).toBe(0);
    expect(resizedHeight(400, 120)).toBe(0);
  });

  it('keeps a taller wanted height, rounded', () => {
    expect(resizedHeight(400, 520.4)).toBe(520);
  });

  it('lets a shrinking row go shorter, down to its floor', () => {
    expect(resizedHeight(400, 250.6, true)).toBe(251);
    expect(resizedHeight(400, 40, true)).toBe(MIN_SHRINK_PX);
    expect(resizedHeight(400, 520, true)).toBe(520);
  });

  it('drops a shrinking row back to its natural height near it', () => {
    expect(resizedHeight(400, 404, true)).toBe(0);
    expect(resizedHeight(400, 396, true)).toBe(0);
  });
});
