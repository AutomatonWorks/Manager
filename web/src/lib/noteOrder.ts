/* The note cards' order after a drag: the dragged card goes before or after the one it was dropped on. Works on the
   whole list of keys, so a drop made with the Account filter on keeps the hidden cards where they were. */

export function moveCard(keys: string[], dragged: string, target: string, after: boolean): string[] {
  if ((dragged === target) || !keys.includes(dragged) || !keys.includes(target)) {
    return keys;
  }
  const rest = keys.filter((key) => key !== dragged);
  const at = rest.indexOf(target) + (after ? 1 : 0);
  return [...rest.slice(0, at), dragged, ...rest.slice(at)];
}
