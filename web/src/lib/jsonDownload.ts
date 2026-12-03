/* Saves an API response as a pretty-printed .json file through a temporary link (Ultra's downloadJson). */

import { request } from './api';

export async function downloadJson(path: string, filename: string): Promise<void> {
  const data = await request<unknown>(path);
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
