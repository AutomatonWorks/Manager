/* The Svelte transitions the page shares. Svelte runs them as Web Animations, which the reduced-motion rule in
   styles/tokens.css does not reach, so every duration goes through motionMs. */

import { cubicInOut, cubicOut } from 'svelte/easing';
import type { TransitionConfig } from 'svelte/transition';

const POP_MS = 120;
const POP_FROM = 0.88;
const LEAVE_MS = 280;
const OPEN_MS = 240;
const TOAST_MS = 180;
const TOAST_RISE_PX = 10;

export function reducedMotion(): boolean {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function motionMs(duration: number): number {
  return reducedMotion() ? 0 : duration;
}

/** A menu growing out of its button, and back into it: the element's transform-origin says where the button is. */
export const pop: (node: Element) => TransitionConfig = () => ({
  duration: motionMs(POP_MS),
  easing: cubicOut,
  css: (t) => `opacity: ${t}; transform: scale(${POP_FROM + ((1 - POP_FROM) * t)})`,
});

export const toastRise: (node: Element) => TransitionConfig = () => ({
  duration: motionMs(TOAST_MS),
  easing: cubicOut,
  css: (t, u) => `opacity: ${t}; transform: translateY(${u * TOAST_RISE_PX}px)`,
});

/** A row opening its own space in a list, and closing it when it goes. */
export function openRow(node: HTMLElement): TransitionConfig {
  const height = node.offsetHeight;
  return {
    duration: motionMs(OPEN_MS),
    easing: cubicInOut,
    css: (t) => `opacity: ${t}; overflow: hidden; height: ${height * t}px`,
  };
}

function smooth(part: number): number {
  const within = Math.min(1, Math.max(0, part));
  return within * within * (3 - (2 * within));
}

/** A list row the user acted on: it fades, then its gap closes. Any other removal (a filter, an account switch) is
    instant, so `active` is asked when the row goes. */
export function leaveRow(node: HTMLElement, { active }: { active: () => boolean }): TransitionConfig {
  if (!active()) {
    return { duration: 0 };
  }
  const style = getComputedStyle(node);
  const gap = (node.parentElement === null) ? 0 : (parseFloat(getComputedStyle(node.parentElement).rowGap) || 0);
  const height = node.offsetHeight;
  const paddingTop = parseFloat(style.paddingTop);
  const paddingBottom = parseFloat(style.paddingBottom);
  const marginTop = parseFloat(style.marginTop);
  const marginBottom = parseFloat(style.marginBottom);
  return {
    duration: motionMs(LEAVE_MS),
    css: (t) => {
      const opacity = smooth((t - 0.5) * 2);
      const size = smooth(t * 2);
      return `opacity: ${opacity}; overflow: hidden; height: ${height * size}px; padding-top: ${paddingTop * size}px;`
        + ` padding-bottom: ${paddingBottom * size}px; margin-top: ${marginTop * size}px;`
        + ` margin-bottom: ${(marginBottom * size) - (gap * (1 - size))}px;`;
    },
  };
}
