import { expect, test } from 'vitest';
import { anyModalOpen, isCovered, modalClosed, modalOpened } from './modalCover.svelte';

test('only what lies under another modal is covered, and closing the top one uncovers it', () => {
  const edit = modalOpened(30);
  expect(isCovered(edit)).toBe(false);
  const confirm = modalOpened(60);
  const late = modalOpened(30);
  expect([edit, confirm, late].map(isCovered)).toEqual([true, false, true]);
  modalClosed(confirm);
  expect([edit, late].map(isCovered)).toEqual([true, false]);
  modalClosed(late);
  expect(isCovered(edit)).toBe(false);
  expect(anyModalOpen()).toBe(true);
  modalClosed(edit);
  expect(anyModalOpen()).toBe(false);
});
