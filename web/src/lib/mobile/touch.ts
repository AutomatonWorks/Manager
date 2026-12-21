/* Page-wide touch behaviours from Ultra: the data-tip bubble pinned by a tap, --vvh for phone sheets, and
   swipe-down to dismiss a sheet. Each install returns its teardown. */

import { closeTopmost } from '../dialogs/modalStack';

/** CSS shows [data-tip] on hover and focus; a touch screen has no hover, so a tap pins it (.tip-open). */
export function installTapTips(): () => void {
  const touch = window.matchMedia('(hover: none)');
  const onClick = (event: MouseEvent): void => {
    const tip = (event.target as Element | null)?.closest('[data-tip]') ?? null;
    for (const open of document.querySelectorAll('.tip-open')) {
      if (open !== tip) {
        open.classList.remove('tip-open');
      }
    }
    if ((tip !== null) && touch.matches) {
      tip.classList.toggle('tip-open');
    }
  };
  document.addEventListener('click', onClick);
  return () => document.removeEventListener('click', onClick);
}

/** --vvh = the visible height, so a sheet lands above the on-screen keyboard instead of under it. */
export function installViewportHeight(): () => void {
  const sync = (): void => {
    const height = window.visualViewport?.height ?? window.innerHeight;
    document.documentElement.style.setProperty('--vvh', `${height}px`);
  };
  const target: EventTarget = window.visualViewport ?? window;
  target.addEventListener('resize', sync);
  target.addEventListener('scroll', sync);
  sync();
  return () => {
    target.removeEventListener('resize', sync);
    target.removeEventListener('scroll', sync);
  };
}

const CLAIM_PX = 14; // downward travel before this counts as a drag
const SIDEWAYS_RATIO = 1.2; // dy must beat dx by this much to be "downward"
const DISMISS_RATIO = 0.28; // fraction of the sheet's height that dismisses it
const FLICK_SPEED = 0.55; // px/ms: a fast flick dismisses at any distance

interface Drag {
  sheet: HTMLElement;
  x0: number;
  y0: number;
  t0: number;
  dy: number;
  claimed: boolean;
}

function dragStart(target: Element): HTMLElement | null {
  const sheet = target.closest<HTMLElement>('.modal-backdrop > .modal');
  if (sheet === null) {
    return null;
  }
  // only the grab handle (a touch on the sheet itself) or the title bar: scrolling a list never dismisses
  const onChrome = (target === sheet) || (target.closest('.modal-head') !== null);
  if (!onChrome || (target.closest('button, input, select, textarea, [contenteditable]') !== null)) {
    return null;
  }
  return sheet;
}

function claims(dx: number, dy: number): boolean | null {
  if ((dy < -CLAIM_PX) || (Math.abs(dx) > (CLAIM_PX * SIDEWAYS_RATIO))) {
    return null;
  }
  return (dy >= CLAIM_PX) && (Math.abs(dy) >= (Math.abs(dx) * SIDEWAYS_RATIO));
}

/** Swipe a phone sheet down to dismiss it: fires the same Escape the keyboard would, topmost dialog first. */
export function installSheetSwipe(): () => void {
  const phone = window.matchMedia('(max-width: 640px)');
  let drag: Drag | null = null;
  const onStart = (event: TouchEvent): void => {
    drag = null;
    if (!phone.matches || (event.touches.length !== 1)) {
      return;
    }
    const sheet = dragStart(event.target as Element);
    if (sheet !== null) {
      const touch = event.touches[0];
      drag = { sheet, x0: touch.clientX, y0: touch.clientY, t0: performance.now(), dy: 0, claimed: false };
    }
  };
  const onMove = (event: TouchEvent): void => {
    if (drag === null) {
      return;
    }
    const dy = event.touches[0].clientY - drag.y0;
    const dx = event.touches[0].clientX - drag.x0;
    drag.dy = dy;
    if (!drag.claimed) {
      const claimed = claims(dx, dy);
      if (claimed === null) {
        drag = null;
        return;
      }
      if (!claimed) {
        return;
      }
      drag.claimed = true;
      drag.sheet.style.transition = 'none';
    }
    event.preventDefault();
    drag.sheet.style.transform = `translateY(${Math.max(0, dy)}px)`;
  };
  const onEnd = (): void => {
    const ended = drag;
    drag = null;
    if ((ended === null) || !ended.claimed) {
      return;
    }
    ended.sheet.style.transition = '';
    ended.sheet.style.transform = '';
    const speed = ended.dy / Math.max(1, performance.now() - ended.t0);
    if ((ended.dy > (ended.sheet.offsetHeight * DISMISS_RATIO)) || (speed > FLICK_SPEED)) {
      closeTopmost();
    }
  };
  document.addEventListener('touchstart', onStart, { passive: true });
  document.addEventListener('touchmove', onMove, { passive: false });
  document.addEventListener('touchend', onEnd, { passive: true });
  document.addEventListener('touchcancel', onEnd, { passive: true });
  return () => {
    document.removeEventListener('touchstart', onStart);
    document.removeEventListener('touchmove', onMove);
    document.removeEventListener('touchend', onEnd);
    document.removeEventListener('touchcancel', onEnd);
  };
}
