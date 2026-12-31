import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { applyDashboardState, board, setSelection, trackEdits } from './dashboardState.svelte';

const DEBOUNCE_MS = 400;

describe('saving a client', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('sends one save at a time, the latest picks last', async () => {
    const sent: string[] = [];
    const answers: (() => void)[] = [];
    vi.stubGlobal('fetch', vi.fn((_path: string, init: RequestInit) => {
      sent.push((JSON.parse(String(init.body)) as { selection: { mode: string } }).selection.mode);
      return new Promise<Response>((resolve) => answers.push(() => resolve(new Response('{}'))));
    }));
    for (const mode of ['first', 'second', 'third']) {
      setSelection('pc', { mode });
      await vi.advanceTimersByTimeAsync(DEBOUNCE_MS);
    }
    expect(sent).toEqual(['first']);
    answers[0]();
    await vi.advanceTimersByTimeAsync(0);
    expect(sent).toEqual(['first', 'third']);

    const older = { clients: { pc: { selection: { mode: 'first' } } } };
    applyDashboardState(older, ['pc'], trackEdits());
    expect(board.selection.pc.mode).toBe('third');
    answers[1]();
    await vi.advanceTimersByTimeAsync(0);
    applyDashboardState(older, ['pc'], trackEdits());
    expect(board.selection.pc.mode).toBe('first');
  });

  it('keeps a pick saved while an older answer was on its way', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response('{}'))));
    const older = { clients: { pc: { selection: { mode: 'before' } } } };

    const askedBeforeTheEdit = trackEdits();
    setSelection('pc', { mode: 'picked' });
    const askedBeforeTheSave = trackEdits();
    await vi.advanceTimersByTimeAsync(DEBOUNCE_MS);

    applyDashboardState(older, ['pc'], askedBeforeTheEdit);
    expect(board.selection.pc.mode).toBe('picked');
    applyDashboardState(older, ['pc'], askedBeforeTheSave);
    expect(board.selection.pc.mode).toBe('picked');
  });
});
