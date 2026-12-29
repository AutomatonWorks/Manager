/* One modal turning into another: the new one starts at the size of the old one and grows, while a copy of the old
   contents fades out and its own fade in. */

import { reducedMotion } from './transitions';

const GROW_MS = 400;
const GROW_EASE = 'cubic-bezier(0.35, 0, 0.15, 1)';
const OLD_OUT_MS = 110;

export interface WindowSnapshot {
  width: number;
  height: number;
  ghost: HTMLElement;
}

interface FadeTiming {
  duration: number;
  delay: number;
}

/** Taken while the old modal still shows. */
export function snapshotWindow(modal: HTMLElement): WindowSnapshot {
  const ghost = modal.cloneNode(true) as HTMLElement;
  for (const name of ['id', 'role', 'aria-modal', 'aria-labelledby', 'tabindex']) {
    ghost.removeAttribute(name);
  }
  ghost.querySelectorAll('[id]').forEach((node) => node.removeAttribute('id'));
  // disabled, or the focus trap would count them
  ghost.querySelectorAll('button').forEach((button) => (button.disabled = true));
  ghost.classList.add('modal-ghost');
  ghost.inert = true;
  ghost.ariaHidden = 'true';
  return { width: modal.offsetWidth, height: modal.offsetHeight, ghost };
}

export function fadeIn(element: Element | null | undefined, timing: FadeTiming): void {
  if (!reducedMotion()) {
    element?.animate({ opacity: [0, 1] }, { ...timing, easing: 'ease', fill: 'backwards' });
  }
}

export function fadeInText(element: Element, timing: FadeTiming): void {
  if (!reducedMotion()) {
    const { color } = getComputedStyle(element);
    element.animate({ color: ['transparent', color] }, { ...timing, easing: 'ease', fill: 'backwards' });
  }
}

export function growWindow(modal: HTMLElement, body: HTMLElement, from: WindowSnapshot): void {
  if (reducedMotion()) {
    return;
  }
  modal.style.animation = 'none';
  const width = modal.offsetWidth;
  const height = modal.offsetHeight;
  // held at its final size, or its text would wrap again on every frame
  body.style.width = `${body.offsetWidth}px`;
  body.style.height = `${body.offsetHeight}px`;
  body.style.flex = 'none';
  from.ghost.style.width = `${from.width}px`;
  modal.append(from.ghost);
  from.ghost.animate({ opacity: [1, 0] }, { duration: OLD_OUT_MS, easing: 'ease', fill: 'forwards' });
  const growth = modal.animate(
    { width: [`${from.width}px`, `${width}px`], height: [`${from.height}px`, `${height}px`] },
    { duration: GROW_MS, easing: GROW_EASE },
  );
  growth.onfinish = () => {
    from.ghost.remove();
    body.style.width = '';
    body.style.height = '';
    body.style.flex = '';
  };
}
