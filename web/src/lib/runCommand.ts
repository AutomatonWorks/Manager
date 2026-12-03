/* Sending a run from the dashboard, with the answers every run shows: a toast when the automaton took it, its
   own reason when it refused, and a dialog when the command itself failed. */

import { errorText, refusalText, sendCommand } from './api';
import { showMessage, toast } from './dialogs.svelte';
import { refreshAfterAction } from './live.svelte';

/** True when the automaton accepted the run. */
export async function dispatchRun(clientId: string, data: Record<string, unknown>): Promise<boolean> {
  try {
    const result = await sendCommand(clientId, 'run', data);
    if (result.ok) {
      toast('run: accepted');
      return true;
    }
    await showMessage('run failed', refusalText(result));
    return false;
  } catch (error) {
    // a failed command is not a status blip: it must not vanish after 2 s
    await showMessage('Command failed', `run on this client: ${errorText(error)}`);
    return false;
  } finally {
    void refreshAfterAction();
  }
}
