/* The page's two-column breakpoint (Ultra's DESKTOP in notewidth.js and rowsize.js): below it the sections stack
   and there is nothing to resize. Matches the 980px rules in shell.css. */

const DESKTOP = '(min-width: 980px)';

export function isDesktop(): boolean {
  return window.matchMedia(DESKTOP).matches;
}
