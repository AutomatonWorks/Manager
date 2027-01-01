import { describe, expect, it } from 'vitest';
import { snoozeLabel, snoozeRemaining, snoozeTarget } from './calendarSnooze';

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86400;
const NOW = Date.UTC(2026, 11, 31, 12) / 1000;

describe('snoozeTarget', () => {
  it('names the weekday, date and time in the local timezone', () => {
    const local = new Date(2027, 0, 3, 5).getTime() / 1000;
    expect(snoozeTarget(local)).toEqual({ day: 'Sun, 3 Jan', time: '05:00' });
  });

  it('keeps the exact minute', () => {
    const local = new Date(2026, 11, 30, 23, 59, 59).getTime() / 1000;
    expect(snoozeTarget(local)).toEqual({ day: 'Wed, 30 Dec', time: '23:59' });
  });
});

describe('snoozeRemaining', () => {
  const remaining = (seconds: number): string => snoozeRemaining(NOW + seconds, NOW);

  it('rounds up to whole hours', () => {
    expect(remaining(DAY + (8 * HOUR) + (20 * MINUTE))).toBe('in 1d 9h');
    expect(remaining(DAY + (8 * HOUR))).toBe('in 1d 8h');
    expect(remaining((2 * HOUR) + 1)).toBe('in 3h');
    expect(remaining(5 * MINUTE)).toBe('in 1h');
  });

  it('carries 24 hours into the day', () => {
    expect(remaining((23 * HOUR) + MINUTE)).toBe('in 1d');
    expect(remaining(DAY + (23 * HOUR) + MINUTE)).toBe('in 2d');
  });

  it('rounds up to whole days from a week on', () => {
    expect(remaining((6 * DAY) + (22 * HOUR) + MINUTE)).toBe('in 6d 23h');
    expect(remaining((6 * DAY) + (23 * HOUR) + MINUTE)).toBe('in 7d');
    expect(remaining(7 * DAY)).toBe('in 7d');
    expect(remaining((7 * DAY) + MINUTE)).toBe('in 8d');
  });
});

describe('snoozeLabel', () => {
  it('still counts hours down for the snoozed rows', () => {
    const until = new Date(2027, 0, 3, 5).getTime() / 1000;
    expect(snoozeLabel(until, until - (DAY + (8 * HOUR) + (20 * MINUTE)))).toBe('1d 8h sun');
  });
});
