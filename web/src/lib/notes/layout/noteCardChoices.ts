/* Manage > Cards: the switches' pending changes over the server's choices, and each row's second line. */

import type { CardChange, CardChoice } from '../notesTypes';

/** The pending changes with this one in, replacing an earlier change of the same card. */
export function withCardChange(pending: CardChange[], change: CardChange): CardChange[] {
  return [...pending.filter((entry) => entry.key !== change.key), change];
}

/** Whether the row's switch is on: the pending change, else the saved choice. */
export function shownNow(choice: CardChoice, pending: CardChange[]): boolean {
  return pending.find((entry) => entry.key === choice.key)?.shown ?? choice.shown;
}

/** "Zelda Lv42 - UID 1500000003", or what of it is known. */
export function choiceDetail(choice: CardChoice): string {
  const level = (choice.level === null) ? '' : `Lv${choice.level}`;
  const who = [choice.nickname ?? '', level].filter((part) => part !== '').join(' ');
  return (who === '') ? `UID ${choice.uid}` : `${who} - UID ${choice.uid}`;
}
