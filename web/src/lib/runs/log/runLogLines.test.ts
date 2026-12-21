import { describe, expect, it } from 'vitest';
import { levelClass, logClock } from './runLogLines';

describe('a run log line', () => {
  it('shows its time on this device clock, and a line without one as the epoch', () => {
    expect(logClock(new Date(2026, 0, 1, 9, 5, 3).getTime() / 1000)).toBe('09:05:03');
    expect(logClock(undefined)).toBe(logClock(0));
  });

  it('is colored by its level, INFO when it has none', () => {
    expect(levelClass('WARNING')).toBe('lvl-warning');
    expect(levelClass('')).toBe('lvl-info');
    expect(levelClass(undefined)).toBe('lvl-info');
  });
});
