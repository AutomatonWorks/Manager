/* A lasting key per queued step, so its row moves, opens and closes as itself. Steps carry no id, and every poll replaces
   them all, so the keys follow what each step says and where it stands. */

import type { QueueStep } from '../../dashboard/dashboardState.svelte';

export class StepKeys {
  private known: { key: string; text: string }[] = [];
  private made = 0;

  /** The keys of `steps`, in order: the ones they already had, and new ones for steps never seen. */
  of(steps: QueueStep[]): string[] {
    const texts = steps.map((step) => JSON.stringify(step));
    const free = new Set(this.known);
    const found: (string | undefined)[] = texts.map(() => undefined);
    const claim = (index: number, match: { key: string; text: string } | undefined): void => {
      if ((found[index] === undefined) && (match !== undefined) && free.delete(match)) {
        found[index] = match.key;
      }
    };
    // unchanged; then the same step elsewhere; then another text in the same place, which is that step edited
    texts.forEach((text, index) => claim(index, (this.known[index]?.text === text) ? this.known[index] : undefined));
    texts.forEach((text, index) => {
      if (found[index] === undefined) {
        claim(index, [...free].find((entry) => entry.text === text));
      }
    });
    texts.forEach((_text, index) => claim(index, this.known[index]));
    this.known = texts.map((text, index) => ({ key: found[index] ?? this.newKey(), text }));
    return this.known.map((entry) => entry.key);
  }

  /** Told before the steps change, or two steps that say the same could not be told apart. */
  move(from: number, to: number): void {
    this.known.splice(to, 0, this.known.splice(from, 1)[0]);
  }

  remove(index: number): void {
    this.known.splice(index, 1);
  }

  private newKey(): string {
    this.made += 1;
    return `step${this.made}`;
  }
}
