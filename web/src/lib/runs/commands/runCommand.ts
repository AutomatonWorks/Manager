/* Talking to a client from its card (Ultra's clients/commands.js), with the answers every command shows: a toast when
   the client took it, its own reason when it refused, and a dialog when the command itself failed. */

import { errorText, refusalText, sendCommand } from '../../api';
import { forgetAccounts, forgetLocks } from '../../clients/automatonCache';
import { askConfirm, showMessage, toast } from '../../dialogs/dialogs.svelte';
import { refreshAfterAction } from '../../dashboard/live.svelte';

/** True when the client accepted it. With `confirmMessage`, it is asked first; only what cannot be undone asks. */
export async function sendCmd(
  clientId: string,
  action: string,
  data: Record<string, unknown>,
  confirmMessage = '',
  okLabel = 'Run anyway',
): Promise<boolean> {
  if (confirmMessage && !(await askConfirm('Are you sure?', confirmMessage, okLabel))) {
    return false;
  }
  try {
    const result = await sendCommand(clientId, action, data);
    if (result.ok) {
      toast(`${action}: accepted`);
      return true;
    }
    await showMessage(`${action} failed`, refusalText(result));
    return false;
  } catch (error) {
    // a failed command is not a status blip: it must not vanish after 2 s
    await showMessage('Command failed', `${action} on this client: ${errorText(error)}`);
    return false;
  } finally {
    void refreshAfterAction();
  }
}

/** One step of a run as the manager's run command takes it (routes/Commands.py): a launch mode, or a macro. */
export interface RunStepData {
  account?: string;
  automaton: string;
  mode?: string;
  macro?: string;
  pick?: unknown;
  preset?: unknown;
  onFinish?: string;
  ignoreLocks?: boolean;
  /** the queue's own note of the stage it picked; the manager ignores it */
  label?: string;
}

/** A run, one step or a whole queue: accepted at once, and what became of it shows in the card's run facts. It may
    take or free a lock, so the automatons' kept locks go. */
export function dispatchRun(clientId: string, steps: RunStepData[], confirmMessage = ''): Promise<boolean> {
  for (const step of steps) {
    forgetLocks(clientId, step.automaton);
    if (step.account !== undefined) {
      forgetAccounts(clientId, step.automaton);
    }
  }
  return sendCmd(clientId, 'run', { steps }, confirmMessage);
}
