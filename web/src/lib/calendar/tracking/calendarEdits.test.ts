import { expect, test } from 'vitest';
import { makePayload, makeRow } from '../calendarFixture';
import { compactSections, completedSections, upcomingSections } from '../rows/calendarRows';
import { doneChange, patchRow, snoozeChange } from './calendarEdits';

const NOW = 1_500_000;

test('a row marked done moves from the card to Completed, and the undo puts it back', () => {
  const payload = makePayload([makeRow()]);
  const rows = payload.items.zzz ?? [];
  const before = patchRow(payload, rows[0], doneChange(true));
  expect(compactSections(rows, NOW)).toEqual([]);
  expect(completedSections(rows, NOW)).toHaveLength(1);
  patchRow(payload, rows[0], before ?? {});
  expect(rows[0]).toEqual(makeRow());
});

test('a snoozed row moves from the card to Upcoming', () => {
  const payload = makePayload([makeRow()]);
  const rows = payload.items.zzz ?? [];
  patchRow(payload, rows[0], snoozeChange(NOW + 100));
  expect(compactSections(rows, NOW)).toEqual([]);
  expect(upcomingSections(rows, NOW)[0].rows[0].snoozedUntil).toBe(NOW + 100);
});

test("only that account's row changes, and a row that is gone changes nothing", () => {
  const payload = makePayload([makeRow({ account: 'a1' }), makeRow({ account: 'a2' })]);
  patchRow(payload, makeRow({ account: 'a2' }), doneChange(true));
  expect((payload.items.zzz ?? []).map((row) => row.done)).toEqual([false, true]);
  expect(patchRow(payload, makeRow({ key: 'zzz:file:manual:Gone' }), doneChange(true))).toBeNull();
});
