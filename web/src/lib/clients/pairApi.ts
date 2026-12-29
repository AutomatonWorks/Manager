/* PCs asking to join this manager with a PIN (the server's /api/pair routes). The dashboard only ever sees a public
   id and the PC's name: the PIN is typed by the user from the PC's own screen. */

import { request, sendJson } from '../api';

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

export async function fetchPendingPairs(): Promise<PendingPair[]> {
  const body = await request<{ pending: PendingPair[] }>('/api/pair/pending');
  return body.pending;
}

export async function approvePair(id: string, pin: string): Promise<void> {
  await sendJson<{ ok: boolean }>('/api/pair/approve', 'POST', { id, pin });
}

export async function rejectPair(id: string): Promise<void> {
  await sendJson<{ ok: boolean }>('/api/pair/reject', 'POST', { id });
}
