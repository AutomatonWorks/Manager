/* Light / dark. index.html sets data-theme before first paint (the saved choice, else the OS preference);
   this only flips and remembers it. Storage can be blocked (private windows), so it is best effort. */

const STORAGE_KEY = 'ua_theme';

export type Theme = 'light' | 'dark';

export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
}

export function toggleTheme(): Theme {
  const next: Theme = currentTheme() === 'light' ? 'dark' : 'light';
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem(STORAGE_KEY, next);
  } catch {
    // blocked storage: the choice lasts until the page reloads
  }
  return next;
}
