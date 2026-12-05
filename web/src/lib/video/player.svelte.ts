/* Which stream the player is open on (Ultra's watchClient / closeVideo), and the player's fullscreen toggle. */

import { errorText, fetchClients } from '../api';
import { toast } from '../dialogs.svelte';
import type { VideoTarget } from './session';

export const player = $state<{ current: VideoTarget | null }>({ current: null });

/** Looks the client up fresh, as Ultra does, so a client removed since the last poll says so. */
export async function watchClient(clientId: string, automaton: string): Promise<void> {
  try {
    const client = (await fetchClients()).find((candidate) => candidate.clientId === clientId);
    if (client === undefined) {
      toast('client not found');
      return;
    }
    player.current = { clientId, label: client.name || client.clientId, automaton };
  } catch (error) {
    toast(errorText(error));
  }
}

export function closePlayer(): void {
  player.current = null;
}

export function toggleFullscreen(shell: HTMLElement): void {
  if (document.fullscreenElement !== null) {
    void document.exitFullscreen().catch(() => {});
  } else {
    shell.requestFullscreen().catch((error: Error) => toast(`fullscreen failed: ${error.message}`));
  }
}
