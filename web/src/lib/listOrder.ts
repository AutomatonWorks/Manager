/** The items with the one at `from` moved to `to`; the others keep their order. */
export function movedItem<T>(items: T[], from: number, to: number): T[] {
  const next = [...items];
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
}
