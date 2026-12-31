import { describe, expect, it } from 'vitest';
import { makeRow } from '../calendarFixture';
import { buildFields, itemForm, type ItemForm } from './calendarItemForm';
import { MAX_NOTIFY_HOURS, notifyDate, notifyDays, notifyError, notifyPlan, notifyText } from './calendarItemNotify';
import { durationError, steppedDuration } from './thresholdDuration';

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86400;
const NOW = Date.UTC(2026, 5, 10, 12) / 1000;

function opened(remindAt: number | null) {
  const item = makeRow({ remindAt });
  const initial = itemForm(item, 1, NOW);
  const typed = (text: string): ItemForm => ({ ...initial, notifyText: text });
  return { item, initial, typed };
}

describe('notifyText', () => {
  it('shows the time left in days and hours, rounded up to the hour', () => {
    const left = [HOUR, HOUR + 1, 20 * MINUTE, DAY - MINUTE, DAY, (2 * DAY) + (5 * HOUR) + MINUTE];
    expect(left.map((seconds) => notifyText(NOW + seconds, NOW))).toEqual(['1h', '2h', '1h', '1d', '1d', '2d 6h']);
  });

  it('never shows zero for a stored reminder, and nothing without one', () => {
    expect(notifyText(NOW - HOUR, NOW)).toBe('1h');
    expect(notifyText(null, NOW)).toBe('');
  });
});

describe('notifyDays', () => {
  it('sends nothing for an untouched reminder or one put back as it was', () => {
    const { initial, typed } = opened(NOW + (100 * MINUTE));
    expect(initial.notifyText).toBe('2h');
    expect(notifyDays(initial, initial)).toBeUndefined();
    expect(notifyDays(typed('2h'), initial)).toBeUndefined();
  });

  it('sends a changed delay in days', () => {
    const { initial, typed } = opened(NOW + HOUR);
    const sent = { '2d 6h': 2.25, '36h': 1.5, '5': 5, '3650d': 3650 };
    for (const [text, days] of Object.entries(sent)) {
      expect(notifyDays(typed(text), initial), text).toBe(days);
    }
  });

  it('clears for zero or blank', () => {
    const { initial, typed } = opened(NOW + HOUR);
    for (const text of ['', '  ', '0', '0h']) {
      expect(notifyDays(typed(text), initial), text).toBeNull();
    }
  });
});

describe('a refused delay', () => {
  it('stops Save with its reason instead of clearing the reminder', () => {
    const { item, initial, typed } = opened(NOW + HOUR);
    expect(buildFields(typed('soon'), initial, item)).toEqual({ field: 'notifyText', message: 'Enter a time like 2d 12h or 36h.' });
    expect(buildFields(typed('3650d 1h'), initial, item)).toEqual({ field: 'notifyText', message: 'Enter 3650d or less.' });
    expect(notifyError(typed('3650'), initial)).toBe('');
  });

  it('leaves the stored reminder standing', () => {
    const { item, initial, typed } = opened(NOW + HOUR);
    expect(notifyPlan(typed('soon'), initial, item, NOW)).toEqual({ kind: 'scheduled', at: NOW + HOUR });
  });
});

describe('notifyPlan', () => {
  it('keeps the exact stored moment while untouched', () => {
    const at = NOW + (100 * MINUTE) + 0.25;
    const { item, initial } = opened(at);
    expect(notifyPlan(initial, initial, item, NOW + 30)).toEqual({ kind: 'scheduled', at });
  });

  it('counts a changed delay from now and says when Save clears', () => {
    const { item, initial, typed } = opened(NOW + HOUR);
    expect(notifyPlan(typed('1d 6h'), initial, item, NOW + 90)).toEqual({ kind: 'changed', at: NOW + 90 + (30 * HOUR) });
    expect(notifyPlan(typed(''), initial, item, NOW)).toEqual({ kind: 'clearing' });
  });

  it('has nothing to clear without a stored reminder', () => {
    const { item, initial, typed } = opened(null);
    for (const text of ['', '0', 'soon']) {
      expect(notifyPlan(typed(text), initial, item, NOW), text).toEqual({ kind: 'none' });
    }
  });
});

describe('notifyDate', () => {
  const local = (...parts: [number, number, number, number]): number => new Date(...parts).getTime() / 1000;

  it('shows the local day and time, with the year only when it is another one', () => {
    const now = local(2026, 11, 13, 9);
    expect(notifyDate(local(2026, 11, 30, 19), now)).toBe('Wed 30 Dec, 19:00');
    expect(notifyDate(local(2027, 11, 29, 19), now)).toBe('Wed 29 Dec 2027, 19:00');
  });
});

describe('the limit of a delay', () => {
  it('is its own, above the thresholds one', () => {
    expect(durationError('1000d', '', MAX_NOTIFY_HOURS)).toBe('');
    expect(steppedDuration(MAX_NOTIFY_HOURS - 4, 1, MAX_NOTIFY_HOURS)).toBe('3650d');
  });
});
