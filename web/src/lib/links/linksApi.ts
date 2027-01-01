/* Settings > Links and the header strip (server/routes/HeaderLinks.py). Every failure throws an ApiError with the
   server's reason. */

import { request, sendJson } from '../api';

/** What the editor sends for a link. type '' is untyped. */
export interface LinkFields {
  name: string;
  url: string;
  /** '' makes the server find one from the URL */
  favicon: string;
  type: string;
  /** {game: url}: direct links on Game Notes cards (pull trackers: banner cards), menu entries on phones. */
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

export function fetchLinks(): Promise<LinksPayload> {
  return request<LinksPayload>('/api/links');
}

export function createLink(fields: LinkFields): Promise<HeaderLink> {
  return sendJson<HeaderLink>('/api/links', 'POST', fields);
}

export function updateLink(id: string, fields: LinkFields): Promise<HeaderLink> {
  return sendJson<HeaderLink>(`/api/links/${encodeURIComponent(id)}`, 'PUT', fields);
}

export async function deleteLink(id: string): Promise<void> {
  await request<{ ok: boolean }>(`/api/links/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export async function orderLinks(order: string[]): Promise<void> {
  await sendJson<{ links: HeaderLink[] }>('/api/links/order', 'PUT', { order });
}

export function fetchIconSettings(): Promise<IconSettings> {
  return request<IconSettings>('/api/links/settings');
}

export function saveIconSettings(settings: IconSettings): Promise<IconSettings> {
  return sendJson<IconSettings>('/api/links/settings', 'PUT', settings);
}
