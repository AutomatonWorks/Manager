/* Talking to a client from its card (Ultra's clients/commands.js), with the answers every command shows: a toast when
   the client took it, its own reason when it refused, and a dialog when the command itself failed. */

import { errorText, refusalText, sendCommand } from './api';
import { askConfirm, showMessage, toast } from './dialogs.svelte';
import { refreshAfterAction } from './live.svelte';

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

/** A run: accepted at once, and what became of it shows in the card's run facts. */
export function dispatchRun(clientId: string, data: Record<string, unknown>, confirmMessage = ''): Promise<boolean> {
  return sendCmd(clientId, 'run', data, confirmMessage);
}
