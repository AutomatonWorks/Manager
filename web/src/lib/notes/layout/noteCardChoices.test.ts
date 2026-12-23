import { describe, expect, it } from 'vitest';
import { choiceDetail, notifiesNow, shownNow, withCardChange } from './noteCardChoices';
import type { CardChoice } from '../notesTypes';

const CHOICE: CardChoice = {
  key: 'zzz:1500000003',
  account: 'a1',
  accountName: 'Nirvash',
  nickname: 'Zelda',
  level: 42,
  uid: '1500000003',
  shown: true,
  notify: false,
};

describe('Manage > Games & accounts', () => {
  it('describes a row by nickname, level and UID, with what is known', () => {
    expect(choiceDetail(CHOICE)).toBe('Zelda Lv42 - UID 1500000003');
    expect(choiceDetail({ ...CHOICE, level: null })).toBe('Zelda - UID 1500000003');
    expect(choiceDetail({ ...CHOICE, nickname: null, level: null })).toBe('UID 1500000003');
  });

  it('keeps the last change of each card, and the switch follows it', () => {
    let pending = withCardChange([], { key: CHOICE.key, shown: false });
    pending = withCardChange(pending, { key: 'genshin:700000001', shown: true });
    pending = withCardChange(pending, { key: CHOICE.key, shown: true });
    expect(pending).toEqual([
      { key: 'genshin:700000001', shown: true },
      { key: CHOICE.key, shown: true },
    ]);
    expect(shownNow(CHOICE, [{ key: CHOICE.key, shown: false }])).toBe(false);
    expect(shownNow(CHOICE, [])).toBe(true);
  });

  it('keeps Show and Notify apart, both changes of a card in one entry', () => {
    const hidden = withCardChange([], { key: CHOICE.key, shown: false });
    expect(notifiesNow(CHOICE, hidden)).toBe(false);
    const both = withCardChange(hidden, { key: CHOICE.key, notify: true });
    expect(both).toEqual([{ key: CHOICE.key, shown: false, notify: true }]);
    expect(shownNow(CHOICE, both)).toBe(false);
    expect(notifiesNow(CHOICE, both)).toBe(true);
  });
});
