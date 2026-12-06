/* The note cards' order after a drag: the dragged card takes the slot of the one it was dropped on, and the cards in
   between shift one place towards the slot it left. Works on the whole list of keys, so a drop made with the Account
   filter on keeps the hidden cards where they were. */

export function moveCard(keys: string[], dragged: string, target: string): string[] {
  if ((dragged === target) || !keys.includes(dragged) || !keys.includes(target)) {
    return keys;
  }
  const at = keys.indexOf(target);
  const rest = keys.filter((key) => key !== dragged);
  return [...rest.slice(0, at), dragged, ...rest.slice(at)];
}
