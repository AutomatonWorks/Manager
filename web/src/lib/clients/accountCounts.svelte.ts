/* How many accounts each automaton has, as its pickers find out: with several, a step has to say which one it is for. */

import { SvelteMap } from 'svelte/reactivity';

const counts = new SvelteMap<string, number>();

export function rememberAccounts(clientId: string, automaton: string, count: number): void {
  counts.set(`${clientId}/${automaton}`, count);
}

export function hasSeveralAccounts(clientId: string, automaton: string): boolean {
  return (counts.get(`${clientId}/${automaton}`) ?? 0) > 1;
}
