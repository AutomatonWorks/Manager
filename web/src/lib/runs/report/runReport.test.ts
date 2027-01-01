import { describe, expect, it } from 'vitest';
import { accountGroups, retrySteps, weeklyStats } from './history';
import {
  emptyText, errorDetails, gameName, reportClock, reportCount, reportProblems, reportTitle, reportWhen, statusText,
  type ReportEntry, type RunReport,
} from './runReport';

const at = (hour: number, minute: number, day = 30): number => new Date(2026, 11, day, hour, minute).getTime() / 1000;
const NOW = new Date(2026, 11, 30, 20, 0);

function entry(overrides: Partial<ReportEntry> = {}): ReportEntry {
  return {
    step: 1, automaton: 'ZZZ-Automaton', mode: 'Do dailies', account: 'Main', finishedAt: at(18, 6), header: null,
    items: [{ status: 'done', name: 'Coffee', detail: '' }], error: null, ...overrides,
  };
}

function report(overrides: Partial<RunReport> = {}): RunReport {
  return { runId: 'r1', total: 3, startedAt: at(18, 0), endedAt: at(18, 16), entries: [entry()], ...overrides };
}

const reply = (value: RunReport | null, active = false, supported = true) => ({ report: value, active, supported });

describe('the report heading', () => {
  it('tells a queue from a single run, and the current one from the last', () => {
    expect(reportTitle(reply(report(), true))).toBe('Current queue report');
    expect(reportTitle(reply(report()))).toBe('Last queue report');
    expect(reportTitle(reply(report({ total: 1 })))).toBe('Last run report');
    expect(reportTitle(reply(report({ total: 1 }), true))).toBe('Current run report');
    expect(reportTitle(reply(null))).toBe('Report');
    expect(reportTitle(null)).toBe('Report');
  });

  it('shows the span of a run that is over, and only the start of one that goes on', () => {
    expect(reportWhen(report(), NOW)).toBe('18:00 - 18:16');
    expect(reportWhen(report({ endedAt: null }), NOW)).toBe('Started at 18:00');
  });

  it('names the day of anything that is not from today, once', () => {
    expect(reportClock(at(18, 6, 29), NOW)).toBe('29 Dec 18:06');
    expect(reportWhen(report({ startedAt: at(18, 0, 29), endedAt: at(18, 16, 29) }), NOW)).toBe('29 Dec 18:00 - 18:16');
    expect(reportWhen(report({ startedAt: at(23, 50, 29), endedAt: at(0, 20) }), NOW)).toBe('29 Dec 23:50 - 30 Dec 00:20');
  });

  it('counts the reports, the failed tasks and the steps with an error', () => {
    const failed = { status: 'failed', name: 'Mail', detail: 'Mailbox did not open' };
    const crashed = entry({ step: 2, items: [failed, failed], error: { summary: 'Lost', text: 'Lost' } });
    expect(reportCount(report())).toBe('1 report');
    expect(reportCount(report({ entries: [entry(), crashed] }))).toBe('2 reports');
    expect(reportCount(report({ entries: [] }))).toBe('');
    expect(reportProblems(report())).toEqual([]);
    expect(reportProblems(report({ entries: [entry({ items: [failed] })] }))).toEqual(['1 failed task']);
    expect(reportProblems(report({ entries: [entry(), crashed] }))).toEqual(['2 failed tasks', '1 step with an error']);
    expect(reportProblems(report({ entries: [crashed, crashed] }))).toEqual(['4 failed tasks', '1 step with an error']);
  });
});

describe('a report without steps', () => {
  it('says why there is nothing to show', () => {
    const none = report({ entries: [] });
    expect(emptyText(reply(none, true))).toBe('No steps have finished yet.');
    expect(emptyText(reply(none))).toBe('This run produced no task reports.');
    expect(emptyText(reply(null))).toBe('No run to report yet.');
    expect(emptyText(reply(null, false, false))).toBe('Update Automaton Manager on this PC to see its reports.');
  });
});

describe('saved runs', () => {
  const steps = [1, 2, 3, 4, 5].map((step) => ({
    step, automaton: 'ZZZ', mode: 'Dailies', account: 'Alt ' + step, failed: true, reason: 'Lost',
    startedAt: 10, endedAt: 100, version: '1', commonsVersion: '2',
    request: { automaton: 'ZZZ', mode: 'dailies', account: String(step), preset: { account: String(step) },
      ignoreLocks: true, waitForUser: true, onFinish: 'sleep' },
  }));

  it('retries two of five in queue order without changing their original requests', () => {
    expect(retrySteps(steps, [4, 2, 2])).toEqual(['2', '4'].map((account) => ({
      automaton: 'ZZZ', mode: 'dailies', account, preset: { account }, onFinish: 'none',
    })));
    expect(steps[1].request.onFinish).toBe('sleep');
  });

  it('groups repeated accounts and excludes old pins from the weekly results', () => {
    const saved = { ...report(), steps: [steps[0], { ...steps[0], step: 2, failed: false }], pinned: true };
    expect(accountGroups(saved, false)).toHaveLength(1);
    expect(accountGroups(saved, true)[0].elapsed).toBe(90);
    expect(weeklyStats([saved, { ...saved, endedAt: 1 }], at(20, 0))).toEqual([
      { game: 'ZZZ', count: 2, failed: 1, success: 50, average: '1m 30s', errors: [['Lost', 1]] },
    ]);
  });

  it('counts the failed steps themselves and puts the most frequent reason first', () => {
    const many = Array.from({ length: 300 }, (_, index) => ({
      ...steps[0], step: index + 1, failed: index < 4, reason: index === 0 ? 'Lost' : 'Stalled',
    }));
    expect(weeklyStats([{ ...report(), steps: many, pinned: false }], at(20, 0))).toMatchObject([
      { count: 300, failed: 4, success: 99, errors: [['Stalled', 3], ['Lost', 1]] },
    ]);
  });
});

describe('a step', () => {
  it('goes by the name of its game, or of its automaton when that is unknown', () => {
    expect(gameName('HSR-Automaton')).toBe('Honkai: Star Rail');
    expect(gameName('Base-Automaton')).toBe('Base');
  });

  it('puts its statuses in words, an unknown one as plain information', () => {
    expect(['done', 'nothing', 'locked', 'failed', 'info', 'later'].map(statusText))
      .toEqual(['Done', 'Skipped', 'Locked', 'Failed', 'Info', 'Info']);
  });

  it('offers the details of an error only when they add to its summary', () => {
    expect(errorDetails({ summary: 'Lost', text: 'Lost\n' })).toBe('');
    expect(errorDetails({ summary: 'Lost', text: 'Lost\nTraceback' })).toBe('Lost\nTraceback');
  });
});
