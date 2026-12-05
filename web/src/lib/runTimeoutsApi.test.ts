import { describe, expect, it } from 'vitest';
import { typedSeconds } from './runTimeoutsApi';

describe('typedSeconds', () => {
  it('sends a number when the field reads as one', () => {
    expect(typedSeconds('1800')).toBe(1800);
    expect(typedSeconds(' 0 ')).toBe(0);
    expect(typedSeconds('1.5')).toBe(1.5);
  });

  it('sends anything else as typed, for the server to refuse', () => {
    expect(typedSeconds('')).toBe('');
    expect(typedSeconds('soon')).toBe('soon');
  });
});
