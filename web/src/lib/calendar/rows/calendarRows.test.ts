import { describe, expect, it } from 'vitest';
import { bannerRank, bannerTimer, bannerVersion } from '../banners/calendarBanners';
import { doneBody } from '../tracking/calendarDone';
import { makeRow } from '../calendarFixture';
import { currentServerReset, currentWeekStart, nextServerReset } from '../calendarReset';
import {
  calDelta,
  calStatus,
  completedSections,
  compactSections,
  editedTip,
  editTarget,
  timerClass,
  upcomingSections,
} from './calendarRows';
import { snoozeStops } from '../reminders/calendarSnooze';

const HOUR = 3600;
const DAY = 86400;
const utc = (...parts: [number, number, number, number?, number?]): number => Date.UTC(...parts) / 1000;

describe('calDelta', () => {
  it('shows days and hours from a day up', () => {
    expect(calDelta((2 * DAY) + (5 * HOUR) + 59)).toBe('2d 5h');
  });

  it('shows hours and padded minutes below a day', () => {
    expect(calDelta((5 * HOUR) + (7 * 60) + 30)).toBe('5h 07m');
    expect(calDelta(0)).toBe('0h 00m');
  });
});

describe('calStatus', () => {
  const now = 1_500_000;

  it('counts down to the end of a running row in its level colour', () => {
    const status = calStatus(makeRow({ startTime: now - HOUR, endTime: now + (3 * HOUR), level: 'urgent' }), now);
    expect(status).toEqual({ text: 'ends in 3h 00m', level: 'urgent', kind: 'ends' });
    expect(timerClass(status.kind)).toBe('timer timer-end');
  });

  it('keeps a row that has not started plain, whatever its level', () => {
    const status = calStatus(makeRow({ startTime: now + DAY, endTime: now + (3 * DAY), level: 'warn' }), now);
    expect(status).toEqual({ text: 'starts in 1d 0h', level: 'normal', kind: 'starts' });
    expect(timerClass(status.kind)).toBe('timer');
  });

  it('says completed for a done row', () => {
    expect(calStatus(makeRow({ done: true, level: 'done' }), now).text).toBe('completed');
  });
});

describe('the lists', () => {
  const now = 1_500_000;
  const rows = [
    makeRow({ key: 'a', name: 'Late event', category: 'event', endTime: now + (9 * DAY) }),
    makeRow({ key: 'b', name: 'Early event', category: 'event', endTime: now + DAY }),
    makeRow({ key: 'c', name: 'Patch', category: 'notice', endTime: now + DAY }),
    makeRow({ key: 'd', name: 'Far away', category: 'event', soon: false, startTime: now + (5 * DAY), endTime: now + (6 * DAY) }),
    makeRow({ key: 'e', name: 'Sooner away', category: 'event', soon: false, startTime: now + (2 * DAY), endTime: now + (9 * DAY) }),
    makeRow({ key: 'f', name: 'Done late', done: true, endTime: now + (4 * DAY) }),
    makeRow({ key: 'g', name: 'Done early', done: true, endTime: now + DAY }),
    makeRow({ key: 'g:next', name: 'Done early', preview: true, done: false, soon: false, fileKey: 'g' }),
    makeRow({ key: 'h', name: 'Restored after its end', startTime: now - (3 * DAY), endTime: now - DAY }),
    makeRow({ key: 'i', name: 'Ended while snoozed', soon: false, snoozed: true, startTime: now - (5 * DAY), endTime: now - (2 * DAY) }),
    makeRow({ key: 'j', name: 'Done and ended', done: true, startTime: now - (5 * DAY), endTime: now - DAY }),
  ];

  it('the card lists what is active or soon, notices first, in the server order', () => {
    const sections = compactSections(rows, now);
    expect(sections.map((section) => section.category)).toEqual(['notice', 'event']);
    expect(sections[1].rows.map((row) => row.key)).toEqual(['a', 'b']);
    expect(sections.flatMap((section) => section.rows).map((row) => row.key)).not.toContain('h');
  });

  it('Upcoming lists what is not soon and not ended, soonest start first, previews included', () => {
    const keys = upcomingSections(rows, now).flatMap((section) => section.rows.map((row) => row.key));
    expect(keys).toEqual(['e', 'd', 'g:next']);
  });

  it('Completed lists the done rows that have not ended, soonest end first, never a preview', () => {
    const keys = completedSections(rows, now).flatMap((section) => section.rows.map((row) => row.key));
    expect(keys).toEqual(['g', 'f']);
  });
});

describe('editing a row', () => {
  it('edits a preview through its stored key', () => {
    expect(editTarget(makeRow({ key: 'zzz:x:next', fileKey: 'zzz:x', preview: true })).key).toBe('zzz:x');
    expect(editTarget(makeRow({ key: 'zzz:y' })).key).toBe('zzz:y');
  });

  it('names the fields the source no longer updates', () => {
    expect(editedTip(makeRow({ editedFields: ['name', 'end_time'] }))).toBe(
      'Edited by you, so the source no longer updates it: name, end',
    );
  });
});

describe('server resets', () => {
  // Thursday 3 December 2026, 10:00 UTC; Europe is UTC+1, so the reset is 03:00 UTC
  const now = utc(2026, 11, 3, 10);

  it('finds the game day now falls in, and the next reset', () => {
    expect(currentServerReset(1, now)).toBe(utc(2026, 11, 3, 3));
    expect(nextServerReset(1, now)).toBe(utc(2026, 11, 4, 3));
  });

  it('before the reset hour, the game day is still yesterday', () => {
    expect(currentServerReset(1, utc(2026, 11, 3, 2))).toBe(utc(2026, 11, 2, 3));
  });

  it('works west of UTC', () => {
    // America is UTC-5: 04:00 there is 09:00 UTC
    expect(currentServerReset(-5, now)).toBe(utc(2026, 11, 3, 9));
    expect(currentServerReset(-5, utc(2026, 11, 3, 8))).toBe(utc(2026, 11, 2, 9));
  });

  it('the week starts at the Monday reset', () => {
    expect(currentWeekStart(1, now)).toBe(utc(2026, 10, 30, 3));
    expect(currentWeekStart(1, utc(2026, 10, 30, 2))).toBe(utc(2026, 10, 23, 3));
  });
});

describe('snooze stops', () => {
  const now = utc(2026, 11, 3, 10);

  it('are every reset up to the latest moment, then that moment', () => {
    const last = utc(2026, 11, 6, 12);
    expect(snoozeStops(last, 1, now)).toEqual([utc(2026, 11, 4, 3), utc(2026, 11, 5, 3), utc(2026, 11, 6, 3), last]);
  });

  it('is only the end when that comes before the next reset', () => {
    const last = utc(2026, 11, 3, 20);
    expect(snoozeStops(last, 1, now)).toEqual([last]);
  });
});

describe('doneBody', () => {
  const weekStart = 5_000_000;

  it('completes the current occurrence of a plain item', () => {
    expect(doneBody(makeRow({ fileKey: 'k', startTime: 123, account: 'a1' }), true, weekStart)).toEqual({ key: 'k', account: 'a1', done: true, occurrence: 123 });
    expect(doneBody(makeRow({ fileKey: 'k' }), false, weekStart)).toEqual({ key: 'k', account: '', done: false, occurrence: null });
  });

  it('spends and gives back a day of a capped week', () => {
    const row = makeRow({ daysPerWeek: 3, doneCount: 1, doneWeek: weekStart });
    expect(doneBody(row, true, weekStart)).toMatchObject({ doneWeek: weekStart, doneCount: 2 });
    expect(doneBody(row, false, weekStart)).toMatchObject({ doneWeek: weekStart, doneCount: 0 });
  });

  it('counts a week that is over as empty', () => {
    const row = makeRow({ daysPerWeek: 3, doneCount: 3, doneWeek: weekStart - (7 * DAY) });
    expect(doneBody(row, true, weekStart)).toMatchObject({ doneCount: 1 });
    expect(doneBody(row, false, weekStart)).toMatchObject({ doneCount: 0 });
  });

  it('sends no quota for an every-day item', () => {
    expect(doneBody(makeRow({ daysPerWeek: 7 }), true, weekStart)).not.toHaveProperty('doneCount');
  });
});

describe('bannerTimer', () => {
  const now = 1_000_000;

  it('is coloured by the hours left against the thresholds', () => {
    expect(bannerTimer(now + (100 * HOUR), 24, 72, now)?.level).toBe('green');
    expect(bannerTimer(now + (50 * HOUR), 24, 72, now)?.level).toBe('amber');
    expect(bannerTimer(now + (10 * HOUR), 24, 72, now)?.level).toBe('red');
  });

  it('says Ended once over, and nothing without an end', () => {
    expect(bannerTimer(now - 1, 24, 72, now)?.text).toBe('Ended');
    expect(bannerTimer(null, 24, 72, now)).toBeNull();
  });

  it('counts down with the local end time', () => {
    expect(bannerTimer(now + (50 * HOUR), 24, 72, now)?.text).toMatch(/^Ends in 2d 2h \(.+\)$/);
  });
});

describe('banner labels', () => {
  it('writes the version with a single v, and nothing without one', () => {
    expect(bannerVersion('2.5')).toBe('v2.5');
    expect(bannerVersion('v2.5')).toBe('v2.5');
    expect(bannerVersion('')).toBe('');
  });

  it('ranks ZZZ by letter and the other games by stars', () => {
    expect(bannerRank('zzz', 5)).toEqual({ text: 'S', star: false, label: 'S-Rank' });
    expect(bannerRank('zzz', 4)).toEqual({ text: 'A', star: false, label: 'A-Rank' });
    expect(bannerRank('genshin', 5)).toEqual({ text: '5', star: true, label: '5-star' });
    expect(bannerRank('hsr', 4)).toEqual({ text: '4', star: true, label: '4-star' });
  });
});
