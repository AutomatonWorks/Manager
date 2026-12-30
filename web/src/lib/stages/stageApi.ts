/* The stage modal's routes (server/routes/Zzz.py): a client's stage catalog with the rules of each type, the
   preview and Optimize for every flow, and the battery prefill from the HoYoLAB notes. */

import { request, sendJson } from '../api';

export interface StageInfo {
  id: number;
  name: string;
  burnout: boolean;
  /** key of the stage's image (GET /api/zzz/stage-image/{key}), '' when it has none */
  image: string;
}

export type CoffeeMode = 'choose' | 'off' | 'hidden';

export interface StageTypeInfo {
  id: number;
  name: string;
  /** Notorious Hunt counts runs, every other type battery */
  unit: 'battery' | 'runs';
  coffee: CoffeeMode;
  cardsAdjustable: boolean;
  presetAllowed: boolean;
  stages: StageInfo[];
}

/** combat and interactive send an amount; preset never does */
export type AmountFlow = 'combat' | 'interactive';

/** every flow previews; preset's amount is the HoYoLAB battery */
export type PreviewFlow = AmountFlow | 'preset';

export interface PickQuery {
  automaton: string;
  flow: PreviewFlow;
  typeId: number;
  stageId: number;
  amount: number;
  espresso: boolean;
  dailiesDone: boolean;
  cards: number;
}

export type PreviewReply = { notoriousRuns: number } | { batterySpent: number; runs: number[] };

export type OptimizeReply =
  | { applies: false }
  | { applies: true; espresso: boolean; cards: number; cardsApply: boolean; batterySpent: number; runs: number[] };

/** The battery and dailies the notes poller last read for ZZZ (POST /api/zzz/prefill). */
export type Prefill =
  | { available: false }
  | { available: true; batteryCurrent: number; batteryMax: number; dailiesDone: boolean; stale: string | null };

export const NO_PREFILL: Prefill = { available: false };

function url(clientId: string, action: string): string {
  return `/api/clients/${encodeURIComponent(clientId)}/zzz/${action}`;
}

function post<T>(clientId: string, action: string, query: PickQuery): Promise<T> {
  return request<T>(url(clientId, action), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(query),
  });
}

export async function fetchStages(clientId: string, automaton: string): Promise<StageTypeInfo[]> {
  const body = await request<{ types: StageTypeInfo[] }>(`${url(clientId, 'stages')}?automaton=${encodeURIComponent(automaton)}`);
  return body.types;
}

export function fetchPreview(clientId: string, query: PickQuery): Promise<PreviewReply> {
  return post<PreviewReply>(clientId, 'preview', query);
}

export function fetchOptimize(clientId: string, query: PickQuery): Promise<OptimizeReply> {
  return post<OptimizeReply>(clientId, 'optimize', query);
}

/** Of the account with this UID, or of the first one without. Like Ultra, a failed read is no reading at all: the
    modal then asks for the amount. */
export async function fetchPrefill(uid: string): Promise<Prefill> {
  try {
    return await sendJson<Prefill>('/api/zzz/prefill', 'POST', { uid });
  } catch {
    return NO_PREFILL;
  }
}
