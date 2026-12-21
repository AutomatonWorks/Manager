/* Dragging a card's right edge (Ultra's ui/notewidth.js pointerdown handler). The pointer is captured on the
   notes box, which outlives the re-arrangement the first drag causes; touch works through the grip's
   touch-action: none. */

import { flushSync } from 'svelte';
import { isDesktop } from '../../mobile/desktopQuery';
import { ensureLayout, noteLayouts, saveLayout } from './noteLayouts.svelte';
import { GAP_PX, stepShares, type Layout } from './noteWidths';

const SAME_LINE_PX = 1;

function cardsOf(notes: HTMLElement): HTMLElement[] {
  return [...notes.querySelectorAll<HTMLElement>('.card')];
}

function sameLine(card: HTMLElement): HTMLElement[] {
  const top = card.getBoundingClientRect().top;
  const siblings = [...(card.parentElement?.children ?? [])] as HTMLElement[];
  return siblings.filter((other) => Math.abs(other.getBoundingClientRect().top - top) < SAME_LINE_PX);
}

function stepCard(layout: Layout, notes: HTMLElement, key: string, px: number): number {
  const card = cardsOf(notes).find((candidate) => candidate.dataset.key === key);
  if (card === undefined) {
    return 0;
  }
  const box = notes.getBoundingClientRect();
  const line = sameLine(card);
  const next = line[line.indexOf(card) + 1];
  return stepShares({
    layout,
    key,
    nextKey: next?.dataset.key ?? null,
    lineCount: line.length,
    px,
    unit: box.width + GAP_PX,
    spaceRight: box.right - card.getBoundingClientRect().right,
  });
}

/** Starts a width drag on `key`'s right edge; the drag ends itself on release. */
export function beginWidthDrag(event: PointerEvent, notes: HTMLElement, cols: number, key: string): void {
  if (!isDesktop() || (event.button !== 0)) {
    return;
  }
  event.preventDefault();
  notes.setPointerCapture(event.pointerId);
  const widths: Record<string, number> = {};
  for (const card of cardsOf(notes)) {
    widths[card.dataset.key ?? ''] = card.getBoundingClientRect().width;
  }
  const wasFrozen = noteLayouts[cols] !== null;
  const layout = ensureLayout(cols, widths, notes.getBoundingClientRect().width);
  if (!wasFrozen) {
    // the cards move into their rows now, before the first measurement of the drag
    flushSync();
  }
  let x = event.clientX;
  const onMove = (moved: PointerEvent): void => {
    x += stepCard(layout, notes, key, moved.clientX - x);
  };
  const onUp = (): void => {
    notes.removeEventListener('pointermove', onMove);
    notes.removeEventListener('pointerup', onUp);
    notes.removeEventListener('pointercancel', onUp);
    saveLayout(cols);
  };
  notes.addEventListener('pointermove', onMove);
  notes.addEventListener('pointerup', onUp);
  notes.addEventListener('pointercancel', onUp);
}
