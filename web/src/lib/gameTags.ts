import type { GameKey } from './calendar/calendarTypes';

export const GAME_TAG: Record<GameKey, string> = { genshin: 'GI', zzz: 'ZZZ', hsr: 'HSR' };

export function gameTag(game: string): string {
  return GAME_TAG[game as GameKey] ?? game.toUpperCase();
}
