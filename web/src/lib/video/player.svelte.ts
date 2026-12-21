/* Which stream the player is open on (Ultra's watchClient / closeVideo), and the player's fullscreen toggle. */

import { errorText, fetchClients } from '../api';
import { toast } from '../dialogs/dialogs.svelte';
import type { VideoTarget } from './session';

export const player = $state<{ current: VideoTarget | null }>({ current: null });

/** Looks the client up fresh, as Ultra does, so a client removed since the last poll says so. No automaton is named:
    the agent streams whichever of the PC's games is in front, so a queue moving from one game to the next stays in
    view. */
export async function watchClient(clientId: string): Promise<void> {
  try {
    const client = (await fetchClients()).find((candidate) => candidate.clientId === clientId);
    if (client === undefined) {
      toast('client not found');
      return;
    }
    player.current = { clientId, label: client.name || client.clientId, automaton: '' };
  } catch (error) {
    toast(errorText(error));
  }
}

export function closePlayer(): void {
  player.current = null;
}

/* TypeScript's DOM lib dropped lock(): only Chromium on Android implements it. */
type LockableOrientation = ScreenOrientation & { lock?: (orientation: 'landscape') => Promise<void> };

/** The stream is a PC screen, so a phone held upright turns it sideways to fill the display. Desktops and iOS
    reject or lack the lock, which just leaves the orientation alone. Leaving fullscreen releases it. */
function lockLandscape(): void {
  const orientation = screen.orientation as LockableOrientation | undefined;
  void orientation?.lock?.('landscape').catch(() => {});
}

export function toggleFullscreen(shell: HTMLElement): void {
  if (document.fullscreenElement !== null) {
    void document.exitFullscreen().catch(() => {});
  } else {
    shell
      .requestFullscreen()
      .then(lockLandscape)
      .catch((error: Error) => toast(`fullscreen failed: ${error.message}`));
  }
}
