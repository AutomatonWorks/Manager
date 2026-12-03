/* The stage modal's routes (server/routes/Zzz.py): a client's stage catalog with the rules of each type, and the
   preview and Optimize for the two flows that send an amount. */

import { request } from './api';

export interface StageInfo {
  id: number;
  name: string;
  burnout: boolean;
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

export interface PickQuery {
  automaton: string;
  flow: AmountFlow;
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
