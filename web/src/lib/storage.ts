/* localStorage throws rather than returning null when a browser blocks site data (Brave's "block all cookies",
   Firefox's strict mode, a per-site block), so every access goes through here (Ultra's storage.js). */

export function storageGet(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function storageSet(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // blocked: the preference lasts until the page closes
  }
}

export function storageRemove(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // blocked: nothing was stored
  }
}
