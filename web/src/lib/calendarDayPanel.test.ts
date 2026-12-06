import { describe, expect, it } from 'vitest';
import { makePayload, makeRow } from './calendarFixture';
import { chipKind, chipTime, dayTitle, doneRowOf, groupByGame, shiftDay } from './calendarDayPanel';
import { dayChips, monthOccurrences, type Occurrence } from './calendarMonth';

const at = (day: number, hour: number, minute = 0): number => new Date(2026, 11, day, hour, minute).getTime();
const dayStart = at(15, 0);
const dayEnd = at(16, 0);

function occurrence(fields: Partial<Occurrence>): Occurrence {
  return { game: 'zzz', name: 'Chore', kind: 'rm', start: at(15, 10), end: at(15, 20), projected: false, identity: 'zzz:x', row: null, ...fields };
}

function chipOf(fields: Partial<Occurrence>) {
  return dayChips([occurrence(fields)], dayStart, dayEnd, true)[0];
}

describe('groupByGame', () => {
  it('groups the day by game, in the payload order, leaving out games with nothing', () => {
    const [zzz] = makePayload([]).games;
    const games = [
      { ...zzz, key: 'genshin' as const, label: 'Genshin Impact' },
      { ...zzz, key: 'hsr' as const, label: 'Honkai: Star Rail' },
      zzz,
    ];
    const chips = dayChips([
      occurrence({ game: 'zzz', identity: 'a' }),
      occurrence({ game: 'genshin', identity: 'b' }),
      occurrence({ game: 'zzz', identity: 'c' }),
    ], dayStart, dayEnd, true);
    const groups = groupByGame(chips, games);
    expect(groups.map((group) => group.label)).toEqual(['Genshin Impact', 'Zenless Zone Zero']);
    expect(groups.find((group) => group.game === 'zzz')?.chips.map((chip) => chip.occurrence.identity)).toEqual(['a', 'c']);
  });
});

describe('chipTime', () => {
  it('says when an item starts, ends, or both inside the day', () => {
    expect(chipTime(chipOf({ start: at(15, 10), end: at(18, 4) }))).toBe('starts 10:00');
    expect(chipTime(chipOf({ start: at(12, 4), end: at(15, 3, 59) }))).toBe('ends 03:59');
    expect(chipTime(chipOf({ start: at(15, 10), end: at(15, 20, 30) }))).toBe('10:00 - 20:30');
  });

  it('calls one cycle ending as the next starts a refresh', () => {
    const chips = dayChips([occurrence({ start: at(14, 4), end: at(15, 4) }), occurrence({ start: at(15, 4), end: at(16, 4) })], dayStart, dayEnd, true);
    expect(chipTime(chips[0])).toBe('refreshes 04:00');
  });
});

describe('chipKind', () => {
  it('names the type, marking a projected cycle', () => {
    expect(chipKind(chipOf({ kind: 'ch' }))).toBe('Challenge');
    expect(chipKind(chipOf({ kind: 'ev', projected: true }))).toBe('Event (projected)');
  });
});

describe('doneRowOf', () => {
  it('offers done only on the row\'s own current window', () => {
    const start = at(1, 10) / 1000;
    const row = makeRow({ repeatDays: 7, startTime: start, endTime: start + 3600, baseStart: start, baseEnd: start + 3600 });
    const occurrences = monthOccurrences(makePayload([row]), new Date(2026, 11, 1), new Date(2027, 0, 1));
    expect(occurrences.map((each) => doneRowOf(each) !== null)).toEqual([true, false, false, false, false]);
    expect(doneRowOf(occurrence({ row: null }))).toBeNull();
  });
});

describe('day stepping', () => {
  it('steps calendar days across a month end and titles the day', () => {
    expect(shiftDay(at(31, 0), 1)).toBe(new Date(2027, 0, 1).getTime());
    expect(shiftDay(at(1, 0), -1)).toBe(new Date(2026, 10, 30).getTime());
    expect(dayTitle(dayStart)).toBe('Tuesday 15 December');
  });
});
