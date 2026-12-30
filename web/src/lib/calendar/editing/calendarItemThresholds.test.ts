import { describe, expect, it } from 'vitest';
import { makeRow } from '../calendarFixture';
import { buildFields, itemForm } from './calendarItemForm';
import { effectiveThresholds, hasOverrides, inheritedThresholds, isWarningSkipped } from './calendarItemThresholds';

const DAY = 86400;
const HOUR = 3600;
const NOW = Date.UTC(2026, 5, 10, 12) / 1000;
const DEFAULTS = { urgentPct: 15, warnPct: 40, leadH: 48 };
const INHERITED = { redH: 48, amberH: 96, leadH: 48 };

describe('inheritedThresholds', () => {
  const blank = itemForm(null, 1, NOW);
  const lasting = (seconds: number) => inheritedThresholds({ ...blank, end: blank.start + seconds }, DEFAULTS, NOW);

  // the same rows as the server's tests/calendar/test_CalendarTiming.py
  it.each([
    [7 * DAY, 72, 48], [(7 * DAY) - 1, 72, 48], [(7 * DAY) - 60, 72, 48], [(7 * DAY) - 61, 68, 26],
    [10 * DAY, 96, 48], [14 * DAY, 144, 72], [20 * DAY, 192, 72], [(20 * DAY) - 60, 192, 72],
    [DAY, 10, 4], [DAY - 60, 10, 4], [10 * HOUR, 4, 2], [3 * HOUR, 2, 1],
  ])('rounds up for a window of %i seconds', (seconds, amberH, redH) => {
    expect(lasting(seconds)).toEqual({ redH, amberH, leadH: 48 });
  });

  it('does not take binary noise for a started hour, and leaves 0% at zero', () => {
    expect((7 / 100) * 100).toBeGreaterThan(7);
    const form = { ...blank, end: blank.start + (100 * HOUR) };
    expect(inheritedThresholds(form, { urgentPct: 0, warnPct: 7, leadH: 36.5 }, NOW)).toEqual({ redH: 0, amberH: 7, leadH: 36.5 });
  });

  it('counts on one game day for an item that resets daily, until its window is over', () => {
    const daily = { ...blank, repeatable: true, end: blank.start + (14 * DAY) };
    expect(inheritedThresholds(daily, DEFAULTS, NOW)).toEqual({ redH: 4, amberH: 10, leadH: 48 });
    expect(inheritedThresholds(daily, DEFAULTS, daily.end + 1)).toEqual({ redH: 72, amberH: 144, leadH: 48 });
  });
});

describe('effectiveThresholds', () => {
  const blank = itemForm(null, 1, NOW);

  it('takes what is inherited for blank fields and typed durations over it, zero included', () => {
    expect(effectiveThresholds(blank, blank, null, INHERITED)).toEqual(INHERITED);
    const typed = { ...blank, redText: '0', amberText: '36h', leadText: '2d 12h' };
    expect(effectiveThresholds(typed, blank, null, INHERITED)).toEqual({ redH: 0, amberH: 36, leadH: 60 });
  });

  it('keeps the exact stored hours, and matches what Save sends', () => {
    const row = makeRow({ redH: 10, amberH: 10.6, leadH: 7 });
    const initial = itemForm(row, 1, NOW);
    expect([initial.redText, initial.amberText, initial.leadText]).toEqual(['10h', '10.6h', '7h']);
    const edited = { ...initial, redText: '0.3' };
    const effective = effectiveThresholds(edited, initial, row, INHERITED);
    expect(effective).toEqual({ redH: 7.2, amberH: 10.6, leadH: 7 });
    expect(buildFields(edited, initial, row)).toMatchObject(effective);
  });

  it('goes back to what is inherited once a stored field is cleared', () => {
    const row = makeRow({ redH: 10 });
    const initial = itemForm(row, 1, NOW);
    expect(effectiveThresholds({ ...initial, redText: '' }, initial, row, INHERITED).redH).toBe(48);
  });
});

describe('isWarningSkipped', () => {
  it('is skipped unless the warning starts before the urgent level', () => {
    expect(isWarningSkipped({ redH: 10.2, amberH: 10.6, leadH: 48 })).toBe(false);
    expect(isWarningSkipped({ redH: 10.6, amberH: 10.2, leadH: 48 })).toBe(true);
    expect(isWarningSkipped({ redH: 24, amberH: 24, leadH: 48 })).toBe(true);
  });
});

describe('hasOverrides', () => {
  it('counts any typed field, zero included', () => {
    const blank = itemForm(null, 1, NOW);
    expect(hasOverrides(blank)).toBe(false);
    expect(hasOverrides({ ...blank, redText: '0' })).toBe(true);
    expect(hasOverrides({ ...blank, leadText: '2d' })).toBe(true);
  });
});
