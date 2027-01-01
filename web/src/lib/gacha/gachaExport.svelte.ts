import { errorText, fetchClients, type ClientInfo } from '../api';
import { alertUpdate, closeDialog, dialog, openAlert, showMessage } from '../dialogs/dialogs.svelte';
import { exportClient } from './gachaClients';
import { GACHA_TERM, runExport } from './exportJob.svelte';
import { offerLaunch } from './gameLaunch.svelte';

export { GACHA_TERM, gachaResult, type GachaResult } from './exportJob.svelte';

export async function exportGacha(game: string, label: string): Promise<void> {
  const term = GACHA_TERM[game] ?? 'gacha';
  let clients: ClientInfo[];
  try {
    clients = await fetchClients();
  } catch (error) {
    await showMessage("Couldn't reach the manager", errorText(error));
    return;
  }
  const { client, gameOpen } = exportClient(clients, game);
  if (client === null) {
    await showMessage('No client available', `No client online to export ${term} history.`);
    return;
  }
  if (!gameOpen) {
    await offerLaunch(client, game, label);
    return;
  }
  const alert = openAlert(`${label} ${term} history`, `Running ${term} exporter, please wait...`, true);
  const active = () => dialog.current === alert;
  const failure = await runExport(client.clientId, client.name || client.clientId, game, 'confirmModal', active);
  if (active()) {
    if (failure) {
      alertUpdate(failure.title, failure.message, false);
    } else {
      closeDialog(false);
    }
  }
}
