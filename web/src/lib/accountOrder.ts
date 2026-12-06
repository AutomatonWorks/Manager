/* Manage's up / down arrows for accounts: Events & Reminders reorders a game's account ids; Game notes moves a card
   within its game in the notes' own card order (the one dragging the cards sets), so the cards of other games keep
   their places. */

/** The ids with the one at `index` moved by `delta` (-1 up, 1 down). */
export function movedId(ids: string[], index: number, delta: number): string[] {
  const next = [...ids];
  [next[index], next[index + delta]] = [next[index + delta], next[index]];
  return next;
}

/** The full card order with `key` swapped with its neighbour among `gameKeys` (its game's cards, in that order). */
export function movedCard(order: string[], gameKeys: string[], key: string, delta: number): string[] {
  const at = gameKeys.indexOf(key);
  const other = gameKeys[at + delta];
  if ((at < 0) || (other === undefined)) {
    return order;
  }
  return order.map((each) => {
    if (each === key) {
      return other;
    }
    return (each === other) ? key : each;
  });
}

/** The items sorted by their key's place in `order`; keys not in it after them, as they came. */
export function inOrder<T extends { key: string }>(items: T[], order: string[]): T[] {
  const position = new Map(order.map((key, index) => [key, index]));
  return [...items].sort((a, b) => (position.get(a.key) ?? order.length) - (position.get(b.key) ?? order.length));
}
