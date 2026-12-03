import { describe, expect, it } from 'vitest';
import { ago, elapsed } from './format';

describe('ago', () => {
  it('rounds to seconds, minutes or hours', () => {
    expect(ago(42)).toBe('42s ago');
    expect(ago(5 * 60 + 20)).toBe('5m ago');
    expect(ago(3 * 3600 + 1)).toBe('3h ago');
  });

  it('never goes negative when the clocks disagree', () => {
    expect(ago(-30)).toBe('0s ago');
  });
});

describe('elapsed', () => {
  it('shows minutes and padded seconds under an hour', () => {
    expect(elapsed(247)).toBe('4m 07s');
  });

  it('switches to hours and padded minutes past the hour', () => {
    expect(elapsed(3720)).toBe('1h 02m');
  });
});
