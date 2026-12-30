import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchNotesColumns, saveNotesColumns } from './notesApi';

vi.mock('./notesApi', () => ({ fetchNotesColumns: vi.fn(), saveNotesColumns: vi.fn() }));

const fetchColumns = vi.mocked(fetchNotesColumns);
const saveColumns = vi.mocked(saveNotesColumns);

/** A server answer the test gives when it chooses to. */
function heldAnswer(): (columns: number) => void {
  let answer: (columns: number) => void = () => {};
  fetchColumns.mockReturnValueOnce(new Promise((resolve) => (answer = resolve)));
  return (columns) => answer(columns);
}

describe('Cards per row', () => {
  let store: typeof import('./notes.svelte');

  beforeEach(async () => {
    vi.resetModules();
    vi.resetAllMocks();
    store = await import('./notes.svelte');
    fetchColumns.mockResolvedValue(3);
    saveColumns.mockResolvedValue();
    await store.loadNotesColumns();
  });

  it('keeps the preview when a load answers late, then restores what that load saved', async () => {
    const answer = heldAnswer();
    const load = store.loadNotesColumns();
    store.previewNotesColumns(1);
    answer(2);
    await load;
    expect(store.notes.columns).toBe(1);
    store.endNotesColumnsPreview();
    expect(store.notes.columns).toBe(2);
  });

  it('restores the saved count at once, without asking the server', () => {
    fetchColumns.mockClear();
    store.previewNotesColumns(1);
    store.endNotesColumnsPreview();
    expect(store.notes.columns).toBe(3);
    expect(fetchColumns).not.toHaveBeenCalled();
  });

  it('drops an answer asked for before a save', async () => {
    const answer = heldAnswer();
    const load = store.loadNotesColumns();
    store.previewNotesColumns(1);
    await store.commitNotesColumns(1);
    answer(3);
    await load;
    expect(store.notes.columns).toBe(1);
  });

  it('drops an answer older than one already applied', async () => {
    const answerOlder = heldAnswer();
    const olderLoad = store.loadNotesColumns();
    const answerNewer = heldAnswer();
    const newerLoad = store.loadNotesColumns();
    answerNewer(2);
    await newerLoad;
    answerOlder(4);
    await olderLoad;
    expect(store.notes.columns).toBe(2);
  });

  it('keeps the preview for a retry when the save fails, and the old count once it is dropped', async () => {
    saveColumns.mockRejectedValueOnce(new Error('disk full'));
    store.previewNotesColumns(1);
    await expect(store.commitNotesColumns(1)).rejects.toThrow('disk full');
    expect(store.notes.columns).toBe(1);
    store.endNotesColumnsPreview();
    expect(store.notes.columns).toBe(3);
  });
});
