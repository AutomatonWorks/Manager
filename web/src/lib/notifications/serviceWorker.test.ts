import { readFileSync } from 'node:fs';
import { expect, test, vi } from 'vitest';

interface PushEventStub {
  data: { json: () => unknown };
  waitUntil: (work: Promise<unknown>) => void;
}

function loadWorker(tags: string[]) {
  const shown = tags.map((tag) => ({ tag, close: vi.fn() }));
  const showNotification = vi.fn(() => Promise.resolve());
  const getNotifications = ({ tag }: { tag: string }) => Promise.resolve(shown.filter((entry) => entry.tag === tag));
  const handlers = new Map<string, (event: PushEventStub) => void>();
  const scope = {
    addEventListener: (name: string, handler: (event: PushEventStub) => void) => handlers.set(name, handler),
    registration: { showNotification, getNotifications },
  };
  new Function('self', readFileSync('public/sw.js', 'utf-8'))(scope);

  async function push(payload: unknown): Promise<void> {
    const work: Promise<unknown>[] = [];
    handlers.get('push')?.({ data: { json: () => payload }, waitUntil: (job) => work.push(job) });
    await Promise.all(work);
  }
  return { shown, showNotification, push };
}

test('a close push closes only the named notifications and shows nothing', async () => {
  const worker = loadWorker(['note:a:Resin', 'note:a:Expeditions']);
  await worker.push({ close: ['note:a:Resin'] });
  expect(worker.shown[0].close).toHaveBeenCalledOnce();
  expect(worker.shown[1].close).not.toHaveBeenCalled();
  expect(worker.showNotification).not.toHaveBeenCalled();
});

test('an ordinary push is still shown under its tag', async () => {
  const worker = loadWorker([]);
  await worker.push({ title: 'Invented title', body: 'Invented body', tag: 'note:a:Resin' });
  expect(worker.showNotification).toHaveBeenCalledWith(
    'Invented title', expect.objectContaining({ body: 'Invented body', tag: 'note:a:Resin' }));
});
