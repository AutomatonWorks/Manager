/* What the report of a run says, worked out from the manager's data alone (agent/runs/RunReports.py has its shape). */

import { request } from '../../api';
import type { RunStepData } from '../commands/runCommand';
import { LOCALE } from '../../calendar/rows/calendarRows';
import { shortAutomaton } from '../../clients/clients';

export interface ReportItem {
  /** done, nothing, locked, failed or info */
  status: string;
  name: string;
  detail: string;
}

export interface ReportHeader {
  heading: string;
  subheading: string;
  rows: { label: string; value: string }[];
}

export interface ReportEntry {
  /** the step's number in the run; one step can end more than one report */
  step: number;
  automaton: string;
  mode: string;
  account: string;
  finishedAt: number;
  header: ReportHeader | null;
  items: ReportItem[];
  error: { summary: string; text: string } | null;
}

export interface StepInfo {
  step: number;
  automaton: string;
  mode: string;
  account: string;
  startedAt: number;
  endedAt: number;
  failed: boolean;
  outcome?: string;
  reason: string;
  version: string;
  commonsVersion: string;
  request?: RunStepData | null;
}

export interface RunReport {
  source?: string;
  managerVersion?: string;
  steps?: StepInfo[];
  runId: string;
  /** the steps the run was sent with */
  total: number;
  startedAt: number;
  endedAt: number | null;
  entries: ReportEntry[];
}

export interface RunReportReply {
  /** null before any run */
  report: RunReport | null;
  active: boolean;
  /** false when the PC's app is too old to send reports */
  supported: boolean;
}

export function fetchRunReport(clientId: string): Promise<RunReportReply> {
  return request<RunReportReply>(`/api/clients/${encodeURIComponent(clientId)}/run_report`);
}

const GAME_NAMES: Record<string, string> = {
  'Genshin-Automaton': 'Genshin Impact',
  'HSR-Automaton': 'Honkai: Star Rail',
  'ZZZ-Automaton': 'Zenless Zone Zero',
};

export function gameName(automaton: string): string {
  return GAME_NAMES[automaton] ?? shortAutomaton(automaton);
}

const STATUS_TEXT: Record<string, string> = { done: 'Done', nothing: 'Skipped', locked: 'Locked', failed: 'Failed' };

export function statusText(status: string): string {
  return STATUS_TEXT[status] ?? 'Info';
}

export function reportTitle(reply: RunReportReply | null): string {
  if (!reply?.report) {
    return 'Report';
  }
  const kind = reply.report.total > 1 ? 'queue' : 'run';
  return `${reply.active ? 'Current' : 'Last'} ${kind} report`;
}

/** "18:06", with the day in front when it is not today. */
export function reportClock(seconds: number, now: Date = new Date()): string {
  const at = new Date(seconds * 1000);
  const time = at.toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' });
  return at.toDateString() === now.toDateString() ? time : `${at.toLocaleDateString(LOCALE, { day: 'numeric', month: 'short' })} ${time}`;
}

export function reportWhen(report: RunReport, now: Date = new Date()): string {
  const started = reportClock(report.startedAt, now);
  if (report.endedAt === null) {
    return `Started at ${started}`;
  }
  // the day is already in front of the start
  const ended = reportClock(report.endedAt, new Date(report.startedAt * 1000));
  return `${started} - ${ended}`;
}

function counted(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

export function reportCount(report: RunReport): string {
  return report.entries.length > 0 ? counted(report.entries.length, 'report', 'reports') : '';
}

/** What went wrong, for the line under the title: failed tasks, and steps an error cut short. */
export function reportProblems(report: RunReport): string[] {
  const failed = report.entries.flatMap((entry) => entry.items).filter((item) => item.status === 'failed').length;
  const errorSteps = new Set(report.entries.filter((entry) => entry.error !== null).map((entry) => entry.step));
  for (const step of report.steps ?? []) {
    if (step.failed && (step.outcome !== 'completed')) {
      errorSteps.add(step.step);
    }
  }
  const errors = errorSteps.size;
  return [
    failed > 0 ? counted(failed, 'failed task', 'failed tasks') : '',
    errors > 0 ? counted(errors, 'step with an error', 'steps with an error') : '',
  ].filter((text) => text !== '');
}

export function emptyText(reply: RunReportReply): string {
  if (!reply.supported) {
    return 'Update Automaton Manager on this PC to see its reports.';
  }
  if (reply.report === null) {
    return 'No run to report yet.';
  }
  return reply.active ? 'No steps have finished yet.' : 'This run produced no task reports.';
}

/** The error's full text, or '' when it says no more than its summary. */
export function errorDetails(error: { summary: string; text: string }): string {
  const text = error.text.trim();
  return text === error.summary.trim() ? '' : text;
}
