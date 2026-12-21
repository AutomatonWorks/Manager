/* Settings > Links and the header strip (server/routes/HeaderLinks.py). Every failure throws an ApiError with the
   server's reason. */

import { request } from '../api';

/** What the editor sends for a link. type '' is untyped. */
export interface LinkFields {
  name: string;
  url: string;
  /** '' makes the server find one from the URL */
  favicon: string;
  type: string;
  /** {game: url}: with any set, the header icon opens a menu */
  gameLinks: Record<string, string>;
}

export interface HeaderLink extends LinkFields {
  id: string;
  /** the manager's own copy of the favicon; '' until it has one */
  icon: string;
}

export interface LinksPayload {
  links: HeaderLink[];
  /** {key: label}, in the order the editor offers them */
  types: Record<string, string>;
  defaultType: string;
}

export interface IconSettings {
  size: number;
  /** the game notes cards' link icons, in px */
  noteSize: number;
  restyle: boolean;
}

function send<T>(path: string, method: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function fetchLinks(): Promise<LinksPayload> {
  return request<LinksPayload>('/api/links');
}

export function createLink(fields: LinkFields): Promise<HeaderLink> {
  return send<HeaderLink>('/api/links', 'POST', fields);
}

export function updateLink(id: string, fields: LinkFields): Promise<HeaderLink> {
  return send<HeaderLink>(`/api/links/${encodeURIComponent(id)}`, 'PUT', fields);
}

export async function deleteLink(id: string): Promise<void> {
  await request<{ ok: boolean }>(`/api/links/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export async function orderLinks(order: string[]): Promise<void> {
  await send<{ links: HeaderLink[] }>('/api/links/order', 'PUT', { order });
}

export function fetchIconSettings(): Promise<IconSettings> {
  return request<IconSettings>('/api/links/settings');
}

export function saveIconSettings(settings: IconSettings): Promise<IconSettings> {
  return send<IconSettings>('/api/links/settings', 'PUT', settings);
}
