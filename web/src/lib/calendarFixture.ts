/* A calendar row for the tests, with every field at the server's default; override what the test is about. */

import type { CalendarPayload, CalendarRow } from './calendarTypes';

export function makeRow(fields: Partial<CalendarRow> = {}): CalendarRow {
  const key = fields.key ?? 'zzz:file:manual:UserTest';
  const startTime = fields.startTime ?? 1_000_000;
  const endTime = fields.endTime ?? 2_000_000;
  return {
    key,
    game: 'zzz',
    origin: 'user',
    category: 'reminder',
    name: 'Invented chore',
    startTime,
    endTime,
    done: false,
    doneOccurrence: null,
    redH: null,
    amberH: null,
    leadH: null,
    repeatDays: 0,
    repeatMonthlyDay: 0,
    daysPerWeek: 0,
    doneCount: 0,
    doneWeek: null,
    remindAt: null,
    reminderDueAt: null,
    snoozedUntil: null,
    icon: '',
    userEdited: true,
    multiplier: 0,
    upstream: null,
    serverFields: [],
    supersededBy: null,
    forAccount: null,
    account: '',
    fileKey: key,
    baseStart: startTime,
    baseEnd: endTime,
    level: 'normal',
    soon: true,
    preview: false,
    pending: false,
    snoozed: false,
    snoozeMax: endTime,
    recurring: false,
    reminderDue: false,
    editedFields: [],
    revertable: false,
    hidden: false,
    muted: false,
    twin: null,
    ...fields,
  };
}

/** One game (ZZZ on Europe, UTC+1) with the rows given. */
export function makePayload(rows: CalendarRow[], banners: CalendarPayload['banners'] = {}): CalendarPayload {
  return {
    now: 0,
    games: [
      {
        key: 'zzz',
        label: 'Zenless Zone Zero',
        shortLabel: 'ZZZ',
        order: 1,
        region: 'europe',
        enabled: true,
        eventThresholds: { urgentPct: 15, warnPct: 40, leadH: 36 },
        resetUtcOffsetHours: 1,
        enneadFetched: 0,
        awFetched: 0,
        awDocument: null,
        challengeCadenceDays: {},
        defaultChallengeCadenceDays: 42,
      },
    ],
    regions: [],
    categories: ['notice', 'challenge', 'event', 'reminder'],
    categoryLabels: { notice: 'Notices', challenge: 'Challenges', event: 'Events', reminder: 'Reminders' },
    items: { zzz: rows },
    banners,
    accounts: { zzz: [{ id: '', name: '', nickname: '' }] },
    tracking: '',
    multiAccount: false,
  };
}
