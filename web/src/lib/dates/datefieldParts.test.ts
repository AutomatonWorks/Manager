import { describe, expect, it } from 'vitest';
import {
  currentDate, currentParts, dayMonth, daysInMonth, emptyParts, fitDay, isComplete, partsFromUnix, shiftMonth, stepDate,
  unixFromParts, weekdayMondayFirst,
} from './datefieldParts';

// 2026-03-05 14:30:00 UTC
const SAMPLE = Date.UTC(2026, 2, 5, 14, 30, 0) / 1000;

describe('offset conversion', () => {
  it('reads a unix value as the wall clock of a fixed offset', () => {
    expect(partsFromUnix(SAMPLE, 8)).toEqual({ d: 5, m: 3, y: 2026, h: 22, mi: 30 });
    expect(partsFromUnix(SAMPLE, -5)).toEqual({ d: 5, m: 3, y: 2026, h: 9, mi: 30 });
    expect(partsFromUnix(SAMPLE, 0)).toEqual({ d: 5, m: 3, y: 2026, h: 14, mi: 30 });
  });

  it('crosses the day boundary with the offset', () => {
    expect(partsFromUnix(SAMPLE, 10)).toEqual({ d: 6, m: 3, y: 2026, h: 0, mi: 30 });
  });

  it('round-trips through every offset, fractional ones included', () => {
    for (const offset of [-12, -5, 0, 1, 5.5, 8, 14, null]) {
      expect(unixFromParts(partsFromUnix(SAMPLE, offset), offset)).toBe(SAMPLE);
    }
  });

  it('builds a unix value from a wall clock in the offset', () => {
    const parts = { d: 5, m: 3, y: 2026, h: 22, mi: 30 };
    expect(unixFromParts(parts, 8)).toBe(SAMPLE);
  });

  it('drops the seconds', () => {
    expect(unixFromParts(partsFromUnix(SAMPLE + 41, 0), 0)).toBe(SAMPLE);
  });

  it('treats 0 as empty and an incomplete wall clock as 0', () => {
    expect(partsFromUnix(0, 8)).toEqual(emptyParts());
    expect(unixFromParts({ ...emptyParts(), d: 3, m: 2, y: 2026, h: 1 }, 8)).toBe(0);
    expect(isComplete(emptyParts())).toBe(false);
    expect(isComplete(partsFromUnix(SAMPLE, 0))).toBe(true);
  });

  it('follows the browser zone when no offset is given', () => {
    const parts = partsFromUnix(SAMPLE, null);
    const local = new Date(SAMPLE * 1000);
    expect(parts.h).toBe(local.getHours());
    expect(parts.d).toBe(local.getDate());
  });

  it('handles years below 100 without the 1900s mapping', () => {
    const parts = { d: 1, m: 1, y: 50, h: 0, mi: 0 };
    expect(partsFromUnix(unixFromParts(parts, 0), 0).y).toBe(50);
  });
});

describe('calendar arithmetic', () => {
  it('knows month lengths and leap years', () => {
    expect(daysInMonth(2024, 2)).toBe(29);
    expect(daysInMonth(2026, 2)).toBe(28);
    expect(daysInMonth(1900, 2)).toBe(28);
    expect(daysInMonth(2000, 2)).toBe(29);
    expect(daysInMonth(2026, 4)).toBe(30);
    expect(daysInMonth(2026, 12)).toBe(31);
  });

  it('numbers weekdays Monday-first', () => {
    expect(weekdayMondayFirst(2026, 3, 2)).toBe(0); // Monday
    expect(weekdayMondayFirst(2026, 3, 1)).toBe(6); // Sunday
  });

  it('pulls a day back into a shorter month', () => {
    const parts = { ...emptyParts(), d: 31 };
    fitDay(parts, 28);
    expect(parts.d).toBe(28);
    const empty = emptyParts();
    fitDay(empty, 28);
    expect(empty.d).toBeNull();
  });

  it('steps dates across month and year ends', () => {
    expect(stepDate({ y: 2026, m: 3, d: 1 }, -1)).toEqual({ y: 2026, m: 2, d: 28 });
    expect(stepDate({ y: 2026, m: 12, d: 31 }, 1)).toEqual({ y: 2027, m: 1, d: 1 });
  });

  it('shifts the viewed month across years', () => {
    expect(shiftMonth({ y: 2026, m: 1 }, -1)).toEqual({ y: 2025, m: 12 });
    expect(shiftMonth({ y: 2026, m: 12 }, 1)).toEqual({ y: 2027, m: 1 });
    expect(shiftMonth({ y: 2026, m: 6 }, 1)).toEqual({ y: 2026, m: 7 });
  });

  it('reads today in the field\'s zone', () => {
    const lateEvening = Date.UTC(2026, 11, 31, 22, 0, 0);
    expect(currentDate(0, lateEvening)).toEqual({ y: 2026, m: 12, d: 31 });
    expect(currentDate(8, lateEvening)).toEqual({ y: 2027, m: 1, d: 1 });
    const local = new Date(lateEvening);
    expect(currentDate(null, lateEvening)).toEqual({ y: local.getFullYear(), m: local.getMonth() + 1, d: local.getDate() });
  });

  it('counts the day in today\'s month until one is set', () => {
    const today = currentParts(0, SAMPLE * 1000);
    expect(dayMonth(emptyParts(), today)).toEqual({ y: 2026, m: 3 });
    expect(dayMonth({ ...emptyParts(), y: 2024, m: 2 }, today)).toEqual({ y: 2024, m: 2 });
  });
});
