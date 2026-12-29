/* The new theme spreading in a circle from the button that switched it. A browser without view transitions, or a
   reader who asked for less motion, gets the plain switch. */

import { flushSync } from 'svelte';
import { reducedMotion } from './transitions';

const WIPE_MS = 480;

export function wipeTheme(from: Element, change: () => void): void {
  if ((typeof document.startViewTransition !== 'function') || reducedMotion()) {
    change();
    return;
  }
  const box = from.getBoundingClientRect();
  const x = box.left + (box.width / 2);
  const y = box.top + (box.height / 2);
  const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
  const root = document.documentElement;
  // the new page must be drawn in its final colours, not with every button still fading from the old ones
  root.classList.add('theme-wiping');
  const transition = document.startViewTransition(() => flushSync(change));
  void transition.finished.finally(() => root.classList.remove('theme-wiping'));
  transition.ready
    .then(() => {
      root.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: WIPE_MS, easing: 'ease-in-out', pseudoElement: '::view-transition-new(root)' },
      );
    })
    .catch(() => {
      // skipped (a second press, a hidden tab): the theme has changed all the same
    });
}
