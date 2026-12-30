import { describe, expect, it } from 'vitest';
import { makeRow } from '../calendarFixture';
import {
  UNREADABLE_DURATION, accountField, buildFields, fieldError, itemForm, notifyDays, recurringEnd, settledEnd, snapToReset,
} from './calendarItemForm';
import { applyImported, itemJson, parseItemJson } from './calendarItemJson';
import { NOTICE_ICON } from '../../icons/iconsValue';

const DAY = 86400;
const HOUR = 3600;
const utc = (...parts: [number, number, number, number?, number?]): number => Date.UTC(...parts) / 1000;
const NOW = utc(2026, 5, 10, 12);
const LABELS = { zzz: 'Zenless Zone Zero', hsr: 'Honkai: Star Rail' };

describe('itemForm', () => {
  it('opens a new item on the next full game day', () => {
    const form = itemForm(null, 1, NOW);
    expect(form.start).toBe(utc(2026, 5, 11, 3));
    expect(form.end).toBe(form.start + DAY - 60);
    expect(form.category).toBe('reminder');
  });

  it('opens an item on its stored window with thresholds in days', () => {
    const row = makeRow({ baseStart: 1_000_000, baseEnd: 1_000_000 + (10 * DAY), startTime: 5, redH: 36, leadH: 12 });
    const form = itemForm(row, 1, NOW);
    expect([form.start, form.end]).toEqual([1_000_000, 1_000_000 + (10 * DAY)]);
    expect([form.redText, form.amberText, form.leadText]).toEqual(['1d 12h', '', '12h']);
  });

  it('gives a notice with no icon the notice icon', () => {
    expect(itemForm(makeRow({ category: 'notice' }), 1, NOW).icon).toBe(NOTICE_ICON);
  });

  it('shows a short recurring window as its duration and a full one as blank', () => {
    const start = utc(2026, 5, 1, 3);
    const short = makeRow({ repeatDays: 7, baseStart: start, baseEnd: start + (3 * DAY) - 1 });
    const full = makeRow({ repeatDays: 7, baseStart: start, baseEnd: start + (7 * DAY) - 1 });
    expect(itemForm(short, 1, NOW).durationDays).toBe('3');
    expect(itemForm(full, 1, NOW).durationDays).toBe('');
  });

  it('shows a reminder as whole days from now, at least one', () => {
    expect(itemForm(makeRow({ remindAt: NOW + (2.4 * DAY) }), 1, NOW).notifyDays).toBe('2');
    expect(itemForm(makeRow({ remindAt: NOW + HOUR }), 1, NOW).notifyDays).toBe('1');
  });
});

describe('end rules', () => {
  const base = itemForm(null, 1, NOW);

  it('derives a recurring end from the duration, a full cycle when blank', () => {
    expect(recurringEnd({ ...base, recurring: true, cadenceDays: 7, durationDays: '2' })).toBe(base.start + (2 * DAY) - 1);
    expect(recurringEnd({ ...base, recurring: true, cadenceDays: 7, durationDays: '7' })).toBe(base.start + (7 * DAY) - 1);
    expect(recurringEnd({ ...base, recurring: true, cadenceDays: 7, durationDays: '' })).toBe(base.start + (7 * DAY) - 1);
  });

  it('leaves the end alone while a recurrence field is wrong', () => {
    const recurring = { ...base, recurring: true, cadenceDays: 7 };
    expect(recurringEnd({ ...recurring, durationDays: '10' })).toBe(base.end);
    expect(recurringEnd({ ...recurring, cadenceDays: null })).toBe(base.end);
  });

  it('uses the month that starts at start for a monthly item', () => {
    const start = utc(2026, 1, 1, 3);
    expect(recurringEnd({ ...base, start, recurring: true, monthly: true, durationDays: '' })).toBe(start + (28 * DAY) - 1);
  });

  it('only nudges a one-shot end that the start caught up with', () => {
    expect(settledEnd({ ...base, start: 100, end: 500 })).toBe(500);
    expect(settledEnd({ ...base, start: 600, end: 500 })).toBe(660);
  });

  it('snaps to the daily reset on the same server date', () => {
    // 23:30 server (UTC+8) on June 10 is 15:30 UTC; the reset that day is 04:00 server = 20:00 UTC June 9
    expect(snapToReset(utc(2026, 5, 10, 15, 30), 8, 0)).toBe(utc(2026, 5, 9, 20));
    expect(snapToReset(utc(2026, 5, 10, 15, 30), 8, -1)).toBe(utc(2026, 5, 9, 19, 59));
  });
});

describe('buildFields', () => {
  it('sends an untouched item back exactly as stored', () => {
    const row = makeRow({ redH: 10, amberH: 30, leadH: 7, icon: 'mdi:sword', multiplier: 2, daysPerWeek: 3 });
    const form = itemForm(row, 1, NOW);
    expect(buildFields(form, form, row)).toEqual({
      category: 'reminder', name: 'Invented chore', icon: 'mdi:sword', startTime: row.baseStart, endTime: row.baseEnd,
      redH: 10, amberH: 30, leadH: 7, repeatDays: 0, repeatMonthlyDay: 0, daysPerWeek: 3, multiplier: 2,
    });
  });

  it('turns a typed duration into hours and a blank into the default', () => {
    const row = makeRow({ redH: 10 });
    const initial = itemForm(row, 1, NOW);
    const fields = buildFields({ ...initial, redText: '', amberText: '2' }, initial, row);
    expect(fields).toMatchObject({ redH: null, amberH: 48 });
  });

  it('refuses a threshold that is no duration, after every other field', () => {
    const initial = { ...itemForm(null, 1, NOW), name: 'x' };
    const broken = { ...initial, leadText: 'soon', redText: '1000' };
    expect(buildFields({ ...broken, name: '' }, initial, null)).toMatchObject({ field: 'name' });
    expect(buildFields(broken, initial, null)).toEqual({ field: 'leadText', message: 'Enter a time like 2d 12h or 36h.' });
    expect(buildFields({ ...broken, leadText: ' ' }, initial, null)).toEqual({ field: 'redText', message: 'Enter 999d or less.' });
  });

  it('keeps every stored threshold exact when another one is edited', () => {
    const row = makeRow({ redH: 10.666666666666666, amberH: 50000.25, leadH: 36.1 });
    const initial = itemForm(row, 1, NOW);
    expect(buildFields({ ...initial, leadText: '1d 12h' }, initial, row)).toMatchObject({ redH: 10.666666666666666, amberH: 50000.25, leadH: 36 });
  });

  it('sends the cadence or the monthly day, never both', () => {
    const form = itemForm(null, 1, NOW);
    const named = { ...form, name: 'x', recurring: true };
    expect(buildFields({ ...named, cadenceDays: 14 }, form, null)).toMatchObject({ repeatDays: 14, repeatMonthlyDay: 0 });
    expect(buildFields({ ...named, monthly: true, monthlyDay: 31 }, form, null)).toMatchObject({ repeatDays: 0, repeatMonthlyDay: 31 });
  });

  it('refuses the first offending field with its reason', () => {
    const form = itemForm(null, 1, NOW);
    expect(buildFields({ ...form, name: '  ', start: 0 }, form, null)).toEqual({ field: 'name', message: 'Message is required.' });
    expect(buildFields({ ...form, name: 'x', start: 0 }, form, null)).toEqual({ field: 'start', message: 'Start is required.' });
    expect(buildFields({ ...form, name: 'x', end: 0 }, form, null)).toEqual({ field: 'end', message: 'End is required.' });
    expect(buildFields({ ...form, name: 'x', end: form.start }, form, null)).toEqual({ field: 'end', message: 'End must be after start.' });
  });

  it('judges each field on its own, so a correction clears only its own message', () => {
    const form = itemForm(null, 1, NOW);
    const broken = { ...form, name: '', end: form.start };
    expect(fieldError(broken, 'end')).toBe('End must be after start.');
    expect(fieldError({ ...broken, end: form.end }, 'end')).toBe('');
    expect(fieldError({ ...broken, end: form.end }, 'name')).toBe('Message is required.');
  });

  it('refuses a duration that is not a whole number of days within the cycle', () => {
    const form = { ...itemForm(null, 1, NOW), name: 'x', recurring: true, cadenceDays: 7 };
    const refusal = { field: 'duration', message: 'Duration must be a whole number from 1 to 7.' };
    for (const durationDays of ['10', '0', '-1', '2.5', UNREADABLE_DURATION]) {
      expect(buildFields({ ...form, durationDays }, form, null)).toEqual(refusal);
    }
    for (const durationDays of ['', '1', '7']) {
      expect(fieldError({ ...form, durationDays }, 'duration')).toBe('');
    }
    expect(fieldError({ ...form, cadenceDays: 1, durationDays: '2' }, 'duration')).toBe('Duration must be 1 or blank.');
  });

  it('limits a monthly duration to the month that starts at start', () => {
    const form = { ...itemForm(null, 1, NOW), start: utc(2026, 1, 1, 3), recurring: true, monthly: true };
    expect(fieldError({ ...form, durationDays: '28' }, 'duration')).toBe('');
    expect(fieldError({ ...form, durationDays: '29' }, 'duration')).toBe('Duration must be a whole number from 1 to 28.');
  });

  it('refuses a wrong interval or day of month, before the end that follows from it', () => {
    const form = { ...itemForm(null, 1, NOW), name: 'x', recurring: true };
    for (const cadenceDays of [null, 0, 1.5, 3651]) {
      expect(buildFields({ ...form, cadenceDays, end: form.start }, form, null)).toEqual({ field: 'interval', message: 'Interval must be a whole number from 1 to 3650.' });
    }
    for (const monthlyDay of [null, 0, 1.5, 32]) {
      expect(buildFields({ ...form, monthly: true, monthlyDay }, form, null)).toEqual({ field: 'monthlyDay', message: 'Day of month must be a whole number from 1 to 31.' });
    }
  });

  it('ignores recurrence fields that are not in use', () => {
    const form = { ...itemForm(null, 1, NOW), name: 'x' };
    expect(buildFields({ ...form, cadenceDays: null, monthlyDay: 0, durationDays: '99' }, form, null)).toMatchObject({ repeatDays: 0, repeatMonthlyDay: 0 });
    expect(buildFields({ ...form, recurring: true, monthlyDay: null }, form, null)).toMatchObject({ repeatDays: 7 });
    expect(buildFields({ ...form, recurring: true, monthly: true, cadenceDays: null }, form, null)).toMatchObject({ repeatMonthlyDay: 1 });
  });

  it('keeps the daily reset and the schedule independent', () => {
    const form = { ...itemForm(null, 1, NOW), name: 'x', repeatable: true, daysPerWeek: 3 };
    expect(buildFields(form, form, null)).toMatchObject({ daysPerWeek: 3, repeatDays: 0 });
    expect(buildFields({ ...form, recurring: true }, form, null)).toMatchObject({ daysPerWeek: 3, repeatDays: 7 });
  });

  it('sends Notify only when touched, and 0 or blank clears it', () => {
    const form = itemForm(makeRow({ remindAt: NOW + (3 * DAY) }), 1, NOW);
    expect(notifyDays(form, form)).toBeUndefined();
    expect(notifyDays({ ...form, notifyDays: '0' }, form)).toBeNull();
    expect(notifyDays({ ...form, notifyDays: '' }, form)).toBeNull();
    expect(notifyDays({ ...form, notifyDays: '5' }, form)).toBe(5);
  });
});

describe('item JSON', () => {
  const start = NOW + DAY;
  const valid = { game: 'zzz', category: 'event', name: ' Trial ', start_time: start, end_time: start + DAY, red_h: 12 };

  it('exports the stored window in Ultra snake_case', () => {
    const row = makeRow({ baseStart: 10, baseEnd: 20, startTime: 99, remindAt: NOW + (2 * DAY) });
    expect(itemJson(row, NOW)).toMatchObject({ game: 'zzz', start_time: 10, end_time: 20, notify_days: 2 });
  });

  it('imports a valid item and ignores fields it does not know', () => {
    const result = parseItemJson(JSON.stringify({ ...valid, key: 'zzz:other', done: true }), 'zzz', LABELS, NOW);
    expect(result).toEqual({
      ok: true,
      data: {
        category: 'event', name: 'Trial', icon: '', start_time: start, end_time: start + DAY,
        red_h: 12, amber_h: null, lead_h: null, repeat_days: 0, repeat_monthly_day: 0,
      },
    });
  });

  it('refuses another game, bad JSON and broken fields with the reason', () => {
    const error = (raw: string): string => {
      const result = parseItemJson(raw, 'zzz', LABELS, NOW);
      return result.ok ? '' : result.error;
    };
    expect(error(JSON.stringify({ ...valid, game: 'hsr' }))).toContain('for Honkai: Star Rail, not Zenless Zone Zero');
    expect(error('{')).toContain('Invalid JSON');
    expect(error('[]')).toBe('Expected a JSON object.');
    expect(error(JSON.stringify({ ...valid, category: 'quest' }))).toContain('category must be');
    expect(error(JSON.stringify({ ...valid, end_time: start }))).toBe('end_time must be after start_time.');
    expect(error(JSON.stringify({ ...valid, start_time: 0 }))).toContain('sane range');
    expect(error(JSON.stringify({ ...valid, lead_h: 5000 }))).toBe('lead_h must be null or a number 0-999.');
    expect(error(JSON.stringify({ ...valid, repeat_monthly_day: 1.5 }))).toBe('repeat_monthly_day must be an integer 0-31.');
  });

  it('imports thresholds without rounding them', () => {
    const blank = itemForm(null, 1, NOW);
    const result = parseItemJson(JSON.stringify({ ...valid, red_h: 10.6, amber_h: 34.25, lead_h: 0 }), 'zzz', LABELS, NOW);
    const form = result.ok ? applyImported(blank, result.data) : blank;
    expect(buildFields(form, blank, null)).toMatchObject({ redH: 10.6, amberH: 34.25, leadH: 0 });
  });

  it('lays an import over the form, recurrence included', () => {
    const form = itemForm(null, 1, NOW);
    const next = applyImported({ ...form, notifyDays: '4' }, {
      category: 'notice', name: 'Patch', icon: '', start_time: start, end_time: start + (2 * DAY) - 1,
      red_h: 24, amber_h: null, lead_h: null, repeat_days: 7, repeat_monthly_day: 0,
    });
    expect(next).toMatchObject({
      category: 'notice', name: 'Patch', icon: NOTICE_ICON, redText: '1d', recurring: true, cadenceDays: 7,
      durationDays: '2', notifyDays: '4',
    });
  });
});

describe('accountField', () => {
  it('always sends the choice on a create, null for every account', () => {
    const blank = itemForm(null, 1, NOW);
    expect(accountField(blank, blank, null)).toEqual({ forAccount: null });
    expect(accountField({ ...blank, forAccount: 'one' }, blank, null)).toEqual({ forAccount: 'one' });
  });

  it('sends a user item\'s choice only once changed, and never a source item\'s', () => {
    const user = makeRow({ forAccount: 'one' });
    const initial = itemForm(user, 1, NOW);
    expect(accountField(initial, initial, user)).toEqual({});
    expect(accountField({ ...initial, forAccount: '' }, initial, user)).toEqual({ forAccount: null });
    const source = makeRow({ origin: 'api' });
    const sourceForm = itemForm(source, 1, NOW);
    expect(accountField({ ...sourceForm, forAccount: 'two' }, sourceForm, source)).toEqual({});
  });
});
