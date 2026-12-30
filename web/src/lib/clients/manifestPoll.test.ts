import { afterEach, expect, it, vi } from 'vitest';
import { fetchClients } from '../api';

afterEach(() => {
  vi.unstubAllGlobals();
});

it('reuses manifests per PC while updating live status and dropping removed manifests', async () => {
  const replies: unknown[] = [];
  const headers: string[] = [];
  vi.stubGlobal('fetch', async (_path: string, init: RequestInit) => {
    headers.push(new Headers(init.headers).get('X-Manifest-Revision') ?? '');
    return new Response(JSON.stringify(replies.shift()));
  });
  const clients = ['one', 'two'].map((clientId) => ({
    clientId,
    automatons: [{ id: 'game', manifest: { appVersion: clientId }, status: { state: 'closed' } }],
  }));
  const live = clients.map(({ clientId }) => ({
    clientId, automatons: [{ id: 'game', status: { state: 'idle' } }],
  }));
  replies.push({ clients, manifestRevision: 'v1' }, { clients: live, manifestRevision: 'v1' }, { clients: live, manifestRevision: 'v2' });
  await fetchClients();
  const next = await fetchClients();
  expect(next.map((pc) => pc.automatons[0].manifest?.appVersion)).toEqual(['one', 'two']);
  expect(next[0].automatons[0].status.state).toBe('idle');
  expect((await fetchClients())[0].automatons[0].manifest).toBeUndefined();
  expect(headers).toEqual(['-', 'v1', 'v1']);
});
