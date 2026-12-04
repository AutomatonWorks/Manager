import { describe, expect, it } from 'vitest';
import { resizedHeight } from './rowSize';

describe('resizedHeight', () => {
  it('drops the override at or under the natural height', () => {
    expect(resizedHeight(400, 400)).toBe(0);
    expect(resizedHeight(400, 120)).toBe(0);
  });

  it('keeps a taller wanted height, rounded', () => {
    expect(resizedHeight(400, 520.4)).toBe(520);
  });
});
