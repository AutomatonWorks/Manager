/* Inside the installed app on Android, Brave drops target="_blank" links: nothing opens. There, every external link
   that would open a new tab goes to Android as an intent instead, which opens it in the default browser (or in
   the app that owns the address). Everywhere else links behave as usual. */

export function intentUrl(url: URL): string {
  const fallback = encodeURIComponent(url.href);
  const scheme = url.protocol.replace(':', '');
  return `intent://${url.host}${url.pathname}${url.search}#Intent;scheme=${scheme};action=android.intent.action.VIEW;S.browser_fallback_url=${fallback};end`;
}

function externalTarget(event: MouseEvent): URL | null {
  const anchor = (event.target as Element | null)?.closest<HTMLAnchorElement>('a[target="_blank"][href]') ?? null;
  if (anchor === null) {
    return null;
  }
  const url = new URL(anchor.href, location.href);
  const web = (url.protocol === 'https:') || (url.protocol === 'http:');
  return (web && (url.origin !== location.origin)) ? url : null;
}

export function installExternalLinks(): () => void {
  const installedApp = window.matchMedia('(display-mode: standalone)').matches;
  if (!installedApp || !/Android/i.test(navigator.userAgent)) {
    return () => {};
  }
  const onClick = (event: MouseEvent): void => {
    const url = externalTarget(event);
    if (url !== null) {
      event.preventDefault();
      location.href = intentUrl(url);
    }
  };
  document.addEventListener('click', onClick);
  return () => document.removeEventListener('click', onClick);
}
