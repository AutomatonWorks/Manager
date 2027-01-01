import { describe, expect, it } from 'vitest';
import { makePayload, makeRow } from '../calendarFixture';
import { dayChips, filterOccurrences, kindOf, monthGrid, monthOccurrences, type Occurrence } from './calendarMonth';
import type { GameBanners } from '../calendarTypes';

const HOUR = 3600;
const DAY = 86400;
// local time, like the grid's own days
const local = (year: number, month: number, day: number, hour = 0): number => new Date(year, month, day, hour).getTime() / 1000;
const december = [new Date(2026, 11, 1), new Date(2027, 0, 1)] as const;
const all = { game: '' as const, kind: '' as const, projected: true };

describe('monthOccurrences', () => {
  it('places a one-off row by its own window', () => {
    const row = makeRow({ category: 'event', startTime: local(2026, 11, 10, 12), endTime: local(2026, 11, 12, 12) });
    const [occurrence, ...rest] = monthOccurrences(makePayload([row]), ...december);
    expect(rest).toEqual([]);
    expect(occurrence).toMatchObject({ kind: 'ev', projected: false, start: local(2026, 11, 10, 12) * 1000 });
  });

  it('projects an every-N-days item cycle by cycle from its anchor', () => {
    const start = local(2026, 10, 2, 10);
    const row = makeRow({ repeatDays: 7, startTime: start, endTime: start + HOUR, baseStart: start, baseEnd: start + HOUR });
    const days = monthOccurrences(makePayload([row]), ...december).map((occurrence) => new Date(occurrence.start).getDate());
    expect(days).toEqual([7, 14, 21, 28]);
  });

  it('puts a monthly item on the last day of a shorter month, at its server time', () => {
    // 04:00 on the 31st, Europe (UTC+1)
    const start = Date.UTC(2026, 0, 31, 3) / 1000;
    const row = makeRow({ repeatMonthlyDay: 31, startTime: start, endTime: start + DAY, baseStart: start, baseEnd: start + DAY });
    const starts = monthOccurrences(makePayload([row]), new Date(2026, 10, 1), new Date(2026, 11, 1)).map((occurrence) => occurrence.start);
    expect(starts).toContain(Date.UTC(2026, 10, 30, 3));
  });

  it('projects a done recurring item once, not once per row', () => {
    const start = local(2026, 10, 2, 10);
    const cycle = { repeatDays: 7, startTime: start, endTime: start + HOUR, baseStart: start, baseEnd: start + HOUR, fileKey: 'zzz:r' };
    const rows = [makeRow({ ...cycle, key: 'zzz:r', done: true }), makeRow({ ...cycle, key: 'zzz:r:next', preview: true })];
    expect(monthOccurrences(makePayload(rows), ...december)).toHaveLength(4);
  });

  it('projects a challenge with a known cadence, marked as projected', () => {
    const row = makeRow({ category: 'challenge', name: 'Shiyu Defense', startTime: local(2026, 11, 1, 4), endTime: local(2026, 11, 15, 4) });
    const occurrences = monthOccurrences(makePayload([row]), ...december);
    expect(occurrences.map((occurrence) => occurrence.projected)).toEqual([false, true]);
    expect(new Date(occurrences[1].start).getDate()).toBe(29);
    expect(filterOccurrences(occurrences, { ...all, projected: false })).toHaveLength(1);
  });

  it('adds the banner windows as banners', () => {
    const banners: GameBanners = {
      version: '2.5',
      endTime: null,
      characters: { five: [], four: [] },
      weapons: { five: [] },
      special: null,
      calendar: [{ name: 'Limited banner', startTime: local(2026, 11, 2), endTime: local(2026, 11, 20) }],
      next: null,
      redH: 24,
      amberH: 72,
    };
    const [occurrence] = monthOccurrences(makePayload([], { zzz: banners }), ...december);
    expect(occurrence).toMatchObject({ name: 'Limited banner', kind: 'bn' });
    expect(filterOccurrences([occurrence], { ...all, kind: 'ev' })).toEqual([]);
  });

  it("keeps the user's own items of one name apart, and a source's cycles together", () => {
    const start = local(2026, 11, 10, 12);
    const chips = (origin: 'user' | 'api'): number => {
      const rows = ['zzz:a', 'zzz:b'].map((key) => makeRow({ key, origin, startTime: start, endTime: start + HOUR }));
      return dayChips(monthOccurrences(makePayload(rows), ...december), local(2026, 11, 10) * 1000, local(2026, 11, 11) * 1000, true).length;
    };
    expect(chips('user')).toBe(2);
    expect(chips('api')).toBe(1);
  });

  it('maps categories to chip kinds', () => {
    expect(['challenge', 'banner', 'notice', 'reminder', 'event'].map(kindOf)).toEqual(['ch', 'bn', 'no', 'rm', 'ev']);
  });
});

describe('dayChips', () => {
  const dayStart = local(2026, 11, 5) * 1000;
  const dayEnd = local(2026, 11, 6) * 1000;
  const at = (hour: number): number => local(2026, 11, 5, hour) * 1000;
  const occurrence = (start: number, end: number, identity = 'zzz:x'): Occurrence => ({
    game: 'zzz', name: 'Chore', kind: 'rm', start, end, projected: false, identity, row: null, done: false,
  });

  it('merges one cycle ending and the next starting on the same day into a refresh', () => {
    const chips = dayChips([occurrence(at(2) - (DAY * 1000), at(10)), occurrence(at(10), at(10) + (DAY * 1000))], dayStart, dayEnd, true);
    expect(chips).toHaveLength(1);
    expect(chips[0]).toMatchObject({ label: 'Chore refresh', title: 'Chore: refreshes today', endOnly: false });
  });

  it('says so when one occurrence starts and ends the same day', () => {
    const [chip] = dayChips([occurrence(at(8), at(20))], dayStart, dayEnd, true);
    expect(chip).toMatchObject({ label: 'Chore', title: 'Chore: starts and ends today' });
  });

  it('draws an end-only day as an outline, and drops it with end days off', () => {
    const ending = [occurrence(at(8) - (3 * DAY * 1000), at(8))];
    expect(dayChips(ending, dayStart, dayEnd, true)[0]).toMatchObject({ label: 'Chore ends', endOnly: true });
    expect(dayChips(ending, dayStart, dayEnd, false)).toEqual([]);
  });
});

describe('monthGrid', () => {
  it('starts on Monday with blanks before the 1st and marks today', () => {
    const grid = monthGrid(new Date(2026, 11, 1), new Date(2026, 11, 3, 15));
    // 1 December 2026 is a Tuesday
    expect(grid.blanks).toBe(1);
    expect(grid.days).toHaveLength(31);
    expect(grid.days.filter((day) => day.today).map((day) => day.day)).toEqual([3]);
  });
});
