/* The run facts under a client card's title (Ultra's updateRunFacts in clients/header.js): "Run: ZZZ-Automaton step
   2/3 - 4m 07s" with the queue's progress on a meter while a run goes, else "Last run: completed" or "Last run:
   halted (reason)". */

import type { ClientInfo } from '../../api';

export interface RunFact {
  label: 'Run' | 'Last run';
  cls: 'run-live' | 'run-done' | 'run-halted';
  automaton: string;
  text: string;
  /** the run's start in this browser's clock (seconds), for the timer; null after the run */
  startedAt: number | null;
  /** percent of the queue done, for a queue of more than one step */
  progress: number | null;
}

/** `now`: this browser's clock when the client list arrived; the manager sends how long the run has been going,
    not when it started, so the two machines' clocks never have to agree. Nothing for an offline PC. */
export function runFacts(client: ClientInfo, now: number): RunFact[] {
  const run = client.run;
  if (run === null) {
    return [];
  }
  if (run.state === 'running') {
    const many = run.step && (run.total > 1);
    const status = many ? `step ${run.step}/${run.total}` : 'in progress';
    return [
      {
        label: 'Run',
        cls: 'run-live',
        automaton: run.automaton,
        text: run.waitingForUser ? `Waiting for user - ${status}` : status,
        startedAt: Math.round(now - (client.runAge ?? 0)),
        progress: many ? Math.round((run.step / run.total) * 100) : null,
      },
    ];
  }
  if (!run.outcome) {
    return [];
  }
  return [
    {
      label: 'Last run',
      cls: run.outcome === 'completed' ? 'run-done' : 'run-halted',
      automaton: '',
      text: run.reason ? `${run.outcome} (${run.reason})` : run.outcome,
      startedAt: null,
      progress: null,
    },
  ];
}
