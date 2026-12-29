/* The note cards' order after a drag: the dragged card takes the slot of the one it was dropped on, and the cards in
   between shift one place towards the slot it left. Works on the whole list of keys; only the `shown` ones move, so a drop
   made with the Account filter on keeps the hidden cards where they were. */

export function moveCard(keys: string[], dragged: string, target: string, shown: string[] = keys): string[] {
  if ((dragged === target) || !shown.includes(dragged) || !shown.includes(target)) {
    return keys;
  }
  const at = shown.indexOf(target);
  const rest = shown.filter((key) => key !== dragged);
  const moved = [...rest.slice(0, at), dragged, ...rest.slice(at)];
  let next = 0;
  return keys.map((key) => (shown.includes(key) ? moved[next++] : key));
}
