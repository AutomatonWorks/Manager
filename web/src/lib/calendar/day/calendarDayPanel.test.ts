import { describe, expect, it } from 'vitest';
import { makePayload, makeRow } from '../calendarFixture';
import { activeFilters, chipTime, dayTitle, doneRowOf, groupByGame, shiftDay } from './calendarDayPanel';
import { dayChips, monthOccurrences, type Occurrence } from '../month/calendarMonth';

const at = (day: number, hour: number, minute = 0): number => new Date(2026, 11, day, hour, minute).getTime();
const dayStart = at(15, 0);
const dayEnd = at(16, 0);

function occurrence(fields: Partial<Occurrence>): Occurrence {
  return { game: 'zzz', name: 'Chore', kind: 'rm', start: at(15, 10), end: at(15, 20), projected: false, identity: 'zzz:x', row: null, done: false, ...fields };
}

function chipOf(fields: Partial<Occurrence>) {
  return dayChips([occurrence(fields)], dayStart, dayEnd, true)[0];
}

describe('groupByGame', () => {
  it('groups the day by game, in the payload order, leaving out games with nothing', () => {
    const base = makePayload([]);
    const [zzz] = base.games;
    const payload = {
      ...base,
      games: [
        { ...zzz, key: 'genshin' as const, label: 'Genshin Impact' },
        { ...zzz, key: 'hsr' as const, label: 'Honkai: Star Rail' },
        zzz,
      ],
    };
    const chips = dayChips([
      occurrence({ game: 'zzz', identity: 'a' }),
      occurrence({ game: 'genshin', identity: 'b' }),
      occurrence({ game: 'zzz', identity: 'c' }),
    ], dayStart, dayEnd, true);
    const groups = groupByGame(chips, payload);
    expect(groups.map((group) => group.label)).toEqual(['Genshin Impact', 'Zenless Zone Zero']);
    expect(groups.find((group) => group.game === 'zzz')?.shared.map((chip) => chip.occurrence.identity)).toEqual(['a', 'c']);
  });

  it('splits a game\'s day by tracked account, each with its own row to tick', () => {
    const start = at(15, 10) / 1000;
    const window = { startTime: start, endTime: start + 3600, baseStart: start, baseEnd: start + 3600 };
    const rows = [
      makeRow({ key: 'zzz:a', fileKey: 'zzz:a', account: 'one', ...window }),
      makeRow({ key: 'zzz:a', fileKey: 'zzz:a', account: 'two', done: true, ...window }),
      makeRow({ key: 'zzz:b', fileKey: 'zzz:b', name: 'Other chore', account: 'two', ...window }),
    ];
    const payload = {
      ...makePayload(rows),
      accounts: { zzz: [{ id: 'one', name: 'Main', nickname: '' }, { id: 'two', name: 'Alt', nickname: '' }] },
    };
    const occurrences = monthOccurrences(payload, new Date(2026, 11, 1), new Date(2027, 0, 1));
    const [group] = groupByGame(dayChips(occurrences, dayStart, dayEnd, true), payload);
    expect(group.accounts.map((each) => [each.account.id, each.items.length])).toEqual([['one', 1], ['two', 2]]);
    expect(group.accounts[1].items[0].doneRow?.done).toBe(true);
    expect(group.accounts[0].items[0].doneRow?.account).toBe('one');
  });
});

describe('chipTime', () => {
  it('says when an item starts, ends, or both inside the day', () => {
    expect(chipTime(chipOf({ start: at(15, 10), end: at(18, 4) }))).toEqual({ label: 'Starts', time: '10:00' });
    expect(chipTime(chipOf({ start: at(12, 4), end: at(15, 3, 59) }))).toEqual({ label: 'Ends', time: '03:59' });
    expect(chipTime(chipOf({ start: at(15, 10), end: at(15, 20, 30) }))).toEqual({ label: '', time: '10:00 - 20:30' });
  });

  it('calls one cycle ending as the next starts a refresh', () => {
    const chips = dayChips([occurrence({ start: at(14, 4), end: at(15, 4) }), occurrence({ start: at(15, 4), end: at(16, 4) })], dayStart, dayEnd, true);
    expect(chipTime(chips[0])).toEqual({ label: 'Refreshes', time: '04:00' });
  });
});

describe('activeFilters', () => {
  it('says nothing while the month shows everything, or only a game is picked', () => {
    expect(activeFilters({ game: '', kind: '', projected: true }, true)).toEqual([]);
    expect(activeFilters({ game: 'zzz', kind: '', projected: true }, true)).toEqual([]);
  });

  it('names the type picked and what is hidden', () => {
    expect(activeFilters({ game: '', kind: 'ch', projected: true }, true)).toEqual(['Challenge only']);
    expect(activeFilters({ game: '', kind: 'rm', projected: false }, false))
      .toEqual(['Reminder only', 'End dates hidden', 'Projected hidden']);
  });
});

describe('doneRowOf', () => {
  it('offers done only on the row\'s own current window', () => {
    const start = at(1, 10) / 1000;
    const row = makeRow({ repeatDays: 7, startTime: start, endTime: start + 3600, baseStart: start, baseEnd: start + 3600 });
    const occurrences = monthOccurrences(makePayload([row]), new Date(2026, 11, 1), new Date(2027, 0, 1));
    expect(occurrences.map((each) => doneRowOf(each, [row]) !== null)).toEqual([true, false, false, false, false]);
    expect(doneRowOf(occurrence({ row: null }), [row])).toBeNull();
  });
});

describe('day stepping', () => {
  it('steps calendar days across a month end and titles the day', () => {
    expect(shiftDay(at(31, 0), 1)).toBe(new Date(2027, 0, 1).getTime());
    expect(shiftDay(at(1, 0), -1)).toBe(new Date(2026, 10, 30).getTime());
    expect(dayTitle(dayStart)).toBe('Tuesday 15 December');
    expect(dayTitle(dayStart, 'short')).toMatch(/^Tue,? 15 Dec$/);
  });
});
