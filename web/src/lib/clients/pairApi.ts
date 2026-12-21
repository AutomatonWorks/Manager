/* PCs asking to join this manager with a PIN (the server's /api/pair routes). The dashboard only ever sees a public
   id and the PC's name: the PIN is typed by the user from the PC's own screen. */

import { request } from '../api';

export interface PendingPair {
  id: string;
  name: string;
  clientId: string;
  createdAt: number;
}

export const PIN_LENGTH = 4;
const PIN_PATTERN = /^\d{4}$/;

export function isPin(text: string): boolean {
  return PIN_PATTERN.test(text);
}

function post(path: string, body: Record<string, string>): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export async function fetchPendingPairs(): Promise<PendingPair[]> {
  const body = await request<{ pending: PendingPair[] }>('/api/pair/pending');
  return body.pending;
}

export async function approvePair(id: string, pin: string): Promise<void> {
  await post('/api/pair/approve', { id, pin });
}

export async function rejectPair(id: string): Promise<void> {
  await post('/api/pair/reject', { id });
}
