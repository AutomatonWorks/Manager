/* What happens to the game once a run finishes (Ultra's ui/finish.js): the one list, for the Run dropdown (label),
   the queue's narrow column (short), and the confirmation dialog (warn, set only on what cannot be undone). */

export interface FinishAction {
  value: string;
  label: string;
  short: string;
  warn?: string;
}

// "Do nothing" first, and so the default: leaving the game as the run left it can never surprise anyone
export const FINISH_ACTIONS: FinishAction[] = [
  { value: 'none', label: 'Do nothing', short: 'Do nothing' },
  { value: 'minimize', label: 'Minimize game', short: 'Minimize' },
  { value: 'close', label: 'Close game', short: 'Close game', warn: 'close the game' },
  { value: 'sleep', label: 'Sleep PC', short: 'Sleep PC', warn: 'put the PC to sleep' },
];

const BY_VALUE = new Map(FINISH_ACTIONS.map((action) => [action.value, action]));

/** An unknown value shows itself rather than being renamed to the default. */
export function finishShort(value: string | undefined): string {
  const found = BY_VALUE.get(value || 'none');
  return found ? found.short : String(value);
}

export function finishWarning(value: string | undefined): string {
  return BY_VALUE.get(value ?? '')?.warn ?? '';
}

/** Sleeping the PC is the queue's end action: on an earlier step it means leaving the game alone (the agent reads it
    the same way, StepRunner.EndAction). */
export function effectiveFinish(value: string | undefined, last: boolean): string {
  const action = value || 'none';
  return ((action === 'sleep') && (!last)) ? 'none' : action;
}

/** A mode that ends in the game opens it for the player: closing it afterwards would undo the run, so a close it
    carries means leaving the game alone (the agent reads it the same way, RunSteps.WithFinishRules). */
export function inGameFinish(value: string | undefined, endsInGame: boolean): string {
  const action = value || 'none';
  return (endsInGame && (action === 'close')) ? 'none' : action;
}

/** What a step may pick: Sleep PC only on the last one, and never Close game for a mode that ends in the game. */
export function finishOptions(last: boolean, endsInGame = false): FinishAction[] {
  return FINISH_ACTIONS.filter((action) => ((action.value !== 'sleep') || last) && ((action.value !== 'close') || !endsInGame));
}

/** Only the finish actions that cannot be undone are worth a dialog: everything else about a run shows on the card
    a second later anyway. '' when nothing needs asking. */
export function finishConfirmation(steps: { onFinish?: string }[], host: string): string {
  const actions = steps.map((step, index) => effectiveFinish(step.onFinish, index === (steps.length - 1)));
  const kinds = [...new Set(actions.map((action) => finishWarning(action)).filter(Boolean))];
  if (kinds.length === 0) {
    return '';
  }
  return `When this finishes it will ${kinds.join(' and ')} on ${host}.`;
}
