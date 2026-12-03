import { describe, expect, it } from 'vitest';
import { age } from './format';

describe('age', () => {
  it('rounds down to the coarsest unit', () => {
    expect(age(1000, 1003)).toBe('now');
    expect(age(1000, 1042)).toBe('42 s');
    expect(age(1000, 1000 + 5 * 60 + 59)).toBe('5 min');
    expect(age(1000, 1000 + 3 * 3600 + 1)).toBe('3 h');
  });

  it('never goes negative when the clocks disagree', () => {
    expect(age(2000, 1000)).toBe('now');
  });
});
