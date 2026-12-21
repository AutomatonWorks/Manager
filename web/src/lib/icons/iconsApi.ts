/* The icon library's routes (server/routes/Icons.py). */

import { request } from '../api';
import { cleanIcon } from './iconsValue';

export const SEARCH_LIMIT = 999;

export interface IconStatus {
  /** every pack has been downloaded at least once */
  ready: boolean;
  packs: number;
  release: string | null;
  updated: number | null;
  due: boolean;
  scheduled: boolean;
  syncing: boolean;
  lastError: string;
}

export interface PackInfo {
  name?: string;
  total?: number;
  category?: string;
}

export type PackMap = Record<string, PackInfo>;

export function fetchIconStatus(): Promise<IconStatus> {
  return request<IconStatus>('/api/icons/status');
}

export function fetchIconPacks(): Promise<PackMap> {
  return request<PackMap>('/api/icons/packs');
}

/** Every icon of one pack, as stored values. */
export async function fetchPackIcons(prefix: string): Promise<string[]> {
  const body = await request<{ names: string[] }>(`/api/icons/pack/${encodeURIComponent(prefix)}`);
  return body.names.map((name) => cleanIcon(`${prefix}:${name}`)).filter(Boolean);
}

/** Icons whose name has every word of the query, shortest names first; `prefix` narrows to one pack. */
export async function searchIcons(query: string, prefix: string, signal?: AbortSignal): Promise<string[]> {
  const params = new URLSearchParams({ query, limit: String(SEARCH_LIMIT) });
  if (prefix) {
    params.set('prefix', prefix);
  }
  const body = await request<{ icons: string[] }>(`/api/icons/search?${params.toString()}`, { signal });
  return body.icons.map((name) => cleanIcon(name)).filter(Boolean);
}
