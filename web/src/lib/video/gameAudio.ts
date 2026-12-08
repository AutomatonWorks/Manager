/* The game's mute in the watched PC's volume mixer (the command's game_audio action): the same switch as the
   automaton's mute hotkey, so the status bar's speaker follows it. The stream carries everything the PC plays, so a
   muted game is silent on this device too. */

import { sendCommand } from '../api';

/** true or false, or null while the game is closed, has played no sound yet, or the client is too old to say.
    `mute` absent only reads it. `automaton` "" means the game in front, the one the player shows. */
export async function gameMuted(clientId: string, automaton: string, mute?: boolean): Promise<boolean | null> {
  const data: Record<string, unknown> = (mute === undefined) ? { automaton } : { automaton, mute };
  const result = await sendCommand(clientId, 'game_audio', data);
  return (typeof result.muted === 'boolean') ? result.muted : null;
}
