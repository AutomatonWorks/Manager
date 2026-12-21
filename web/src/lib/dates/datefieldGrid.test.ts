import { describe, expect, it } from 'vitest';
import {
  cellLabel, clampSegment, formatSegment, gridValues, monthLeadBlanks, sanitizeTyped, selectValues,
} from './datefieldGrid';

describe('clampSegment', () => {
  it('keeps each segment inside its range', () => {
    expect(clampSegment('m', 15, 31)).toBe(12);
    expect(clampSegment('m', 0, 31)).toBe(1);
    expect(clampSegment('h', 24, 31)).toBe(23);
    expect(clampSegment('h', 0, 31)).toBe(0);
    expect(clampSegment('mi', 75, 31)).toBe(59);
    expect(clampSegment('y', 0, 31)).toBe(1);
    expect(clampSegment('y', 12000, 31)).toBe(9999);
  });

  it('limits the day to the length of its month', () => {
    expect(clampSegment('d', 31, 28)).toBe(28);
    expect(clampSegment('d', 31, 31)).toBe(31);
    expect(clampSegment('d', 0, 30)).toBe(1);
  });
});

describe('typing', () => {
  it('keeps digits only, cut to the width', () => {
    expect(sanitizeTyped('1a2', 2)).toBe('12');
    expect(sanitizeTyped('20281', 4)).toBe('2028');
    expect(sanitizeTyped('x', 2)).toBe('');
  });

  it('pads to the segment width', () => {
    expect(formatSegment('d', 5)).toBe('05');
    expect(formatSegment('y', 7)).toBe('0007');
    expect(formatSegment('mi', 0)).toBe('00');
  });
});

describe('grids', () => {
  it('lists the days of the month', () => {
    expect(gridValues('d', 28, 2026)).toHaveLength(28);
    expect(gridValues('d', 31, 2026)[30]).toBe(31);
  });

  it('offers every 5th minute and every hour and month', () => {
    expect(gridValues('mi', 31, 2026)).toEqual([0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]);
    expect(gridValues('h', 31, 2026)).toHaveLength(24);
    expect(gridValues('m', 31, 2026)).toHaveLength(12);
  });

  it('windows the year around the set one and stays in range', () => {
    expect(gridValues('y', 31, 2026)).toEqual([2025, 2026, 2027]);
    expect(gridValues('y', 31, 1)).toEqual([1, 2]);
    expect(gridValues('y', 31, 9999)).toEqual([9998, 9999]);
  });

  it('names months on the grid only', () => {
    expect(cellLabel('m', 3)).toBe('Mar');
    expect(cellLabel('d', 3)).toBe('03');
  });

  it('keeps an off-grid current value in the touch lists', () => {
    expect(selectValues('mi', 31, 2026, 7)).toContain(7);
    expect(selectValues('mi', 31, 2026, 7)).toEqual([0, 5, 7, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]);
    expect(selectValues('y', 31, 2026, 2040)).toEqual([2025, 2026, 2027, 2028, 2029, 2030, 2031, 2040]);
    expect(selectValues('y', 31, 2026, null)[0]).toBe(2025);
  });

  it('puts the 1st under its weekday', () => {
    expect(monthLeadBlanks(2026, 3)).toBe(6);
    expect(monthLeadBlanks(2026, 6)).toBe(0);
  });
});
