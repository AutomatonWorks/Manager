/* Reordering accounts in Game notes' Manage: a card moves within its game in the notes' own card order (the one
   dragging the cards sets), so the cards of other games keep their places. */

import { movedItem } from '../listOrder';

/** The full card order after moving one of `gameKeys` (a game's cards, in that order): they fill the places the game
    already had. */
export function movedCard(order: string[], gameKeys: string[], from: number, to: number): string[] {
  const own = movedItem(gameKeys, from, to).filter((key) => order.includes(key));
  let next = 0;
  return order.map((key) => {
    if (!own.includes(key)) {
      return key;
    }
    next += 1;
    return own[next - 1];
  });
}

/** The items sorted by their key's place in `order`; keys not in it after them, as they came. */
export function inOrder<T extends { key: string }>(items: T[], order: string[]): T[] {
  const position = new Map(order.map((key, index) => [key, index]));
  return [...items].sort((a, b) => (position.get(a.key) ?? order.length) - (position.get(b.key) ?? order.length));
}
