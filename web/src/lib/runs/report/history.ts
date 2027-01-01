import { request, sendJson } from '../../api';
import type { RunStepData } from '../commands/runCommand';
import { gameName, reportWhen, type RunReport, type StepInfo } from './runReport';

export type Summary = Omit<RunReport, 'entries'> & { pinned: boolean };
export interface Archive {
  report: RunReport;
  pinned: boolean;
  files: { name: string; size: number }[];
}

export function historyPath(clientId: string, runId?: string): string {
  const path = '/api/clients/' + encodeURIComponent(clientId) + '/run_history';
  return runId ? path + '/' + encodeURIComponent(runId) : path;
}

export async function listRuns(clientId: string): Promise<Summary[]> {
  const result = await request<{ runs: Summary[] }>(historyPath(clientId));
  return result.runs;
}

export function pinRun(clientId: string, runId: string, pinned: boolean): Promise<{ pinned: boolean }> {
  return sendJson(historyPath(clientId, runId) + '/pin', 'PUT', { pinned });
}

export function runLabel(run: Summary): string {
  const steps = run.steps ?? [];
  const games = [...new Set(steps.map((step) => gameName(step.automaton)))].join(', ');
  const failed = steps.filter((step) => step.failed).length;
  return [run.pinned ? 'Pinned' : '', reportWhen({ ...run, entries: [] }), games, run.source,
    failed ? failed + ' failed' : ''].filter(Boolean).join(' - ');
}

export function duration(seconds: number): string {
  const rounded = Math.max(0, Math.round(seconds));
  return rounded < 60 ? rounded + 's' : Math.floor(rounded / 60) + 'm ' + (rounded % 60) + 's';
}

export function retrySteps(steps: StepInfo[], selected: number[]): RunStepData[] {
  return steps.flatMap((step) => {
    if (!step.failed || !step.request || !selected.includes(step.step)) {
      return [];
    }
    const request = { ...step.request, onFinish: 'none' };
    delete request.waitForUser;
    delete request.ignoreLocks;
    return [request];
  });
}

export function accountGroups(report: RunReport, errorsOnly: boolean) {
  const groups = new Map<string, StepInfo[]>();
  for (const step of report.steps ?? []) {
    if (errorsOnly && !step.failed) {
      continue;
    }
    const key = JSON.stringify([step.automaton, step.account]);
    const group = groups.get(key) ?? [];
    group.push(step);
    groups.set(key, group);
  }
  return [...groups.values()].map((steps) => ({
    first: steps[0], steps, elapsed: steps.reduce((sum, step) => sum + step.endedAt - step.startedAt, 0),
  }));
}

export function weeklyStats(runs: Summary[], now = Date.now() / 1000) {
  const byGame = new Map<string, StepInfo[]>();
  for (const run of runs) {
    if (!run.endedAt || (run.endedAt < now - 7 * 86400)) {
      continue;
    }
    for (const step of run.steps ?? []) {
      if (!step.failed && step.outcome && (step.outcome !== 'completed')) {
        continue;
      }
      const group = byGame.get(step.automaton) ?? [];
      group.push(step);
      byGame.set(step.automaton, group);
    }
  }
  return [...byGame].map(([game, steps]) => {
    const errors = new Map<string, number>();
    const failed = steps.filter((step) => step.failed);
    for (const step of failed) {
      errors.set(step.reason, (errors.get(step.reason) ?? 0) + 1);
    }
    const elapsed = steps.reduce((sum, step) => sum + step.endedAt - step.startedAt, 0);
    return { game, count: steps.length, failed: failed.length, success: Math.round(100 * (1 - failed.length / steps.length)),
      average: duration(elapsed / steps.length), errors: [...errors].sort((a, b) => b[1] - a[1]) };
  });
}
