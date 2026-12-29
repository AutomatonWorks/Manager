import { expect, it } from 'vitest';
import { nextRunFor, type Schedule } from './scheduleRules';
import { applySchedules, scheduleStore } from './schedules.svelte';

it("reads the next run off the manager's clock, not the browser's", () => {
  const schedule: Schedule = {
    id: 'a1', clientId: 'c1', steps: [{ automaton: 'Test-Automaton', mode: 'dailies', onFinish: 'none' }],
    at: '09:00', days: [], wake: true, enabled: true,
  };
  applySchedules({ schedules: [schedule], now: '2026-05-01T09:30:00' });
  expect(nextRunFor(scheduleStore.list, 'Test-Automaton', new Date(scheduleStore.now))).toEqual(new Date(2026, 4, 2, 9, 0));
});
