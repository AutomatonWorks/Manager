/* Which PC runs a game's pull history export (Ultra's pickClient in gacha.js): the script reads the game's own cache,
   so it has to run where the game does, and only once the game is up, since the game is what fills that cache. */

import type { AutomatonEntry, ClientInfo } from '../api';

/** The game exes an automaton's game_exe can name, lowercase: the global and the mainland Genshin client. */
const GAME_IMAGES: Record<string, string[]> = {
  genshin: ['genshinimpact.exe', 'yuanshen.exe'],
  zzz: ['zenlesszonezero.exe'],
  hsr: ['starrail.exe'],
};

export interface ExportClient {
  client: ClientInfo | null;
  gameOpen: boolean;
}

/** The launch mode every automaton has that enters the game and stays there. */
export const LOG_IN_MODE = 'log_in';

function automatonsOf(client: ClientInfo, game: string): AutomatonEntry[] {
  const images = GAME_IMAGES[game] ?? [];
  return client.automatons.filter((entry) => (entry.game !== undefined) && images.includes(entry.game.image.toLowerCase()));
}

function playsGame(client: ClientInfo, game: string, openOnly: boolean): boolean {
  return automatonsOf(client, game).some((entry) => !openOnly || (entry.game?.state === 'open'));
}

/** The automaton on that PC that can log into the game, or null. */
export function gameLauncher(client: ClientInfo, game: string): AutomatonEntry | null {
  const launcher = automatonsOf(client, game).find((entry) => {
    return entry.manifest?.launchModes.some((mode) => mode.key === LOG_IN_MODE) ?? false;
  });
  return launcher ?? null;
}

/** An online PC with the game open, or else one that has the game at all (gameOpen false), or null. */
export function exportClient(clients: ClientInfo[], game: string): ExportClient {
  const withGame = clients.filter((client) => client.online && playsGame(client, game, false));
  const open = withGame.find((client) => playsGame(client, game, true));
  return { client: open ?? withGame[0] ?? null, gameOpen: open !== undefined };
}
