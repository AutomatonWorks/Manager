/* Swipe right from the left edge to pull the phone drawer out, swipe left on it to push it back. The drawer
   follows the finger; letting go past the threshold (or flicking) settles it open or closed. */

import { PHONE, phoneNav, setDrawerOpen } from './phoneNav.svelte';

const EDGE_PX = 24; // an opening swipe has to start this close to the left edge
const CLAIM_PX = 12; // sideways travel before the gesture counts as a drag
const SIDEWAYS_RATIO = 1.2; // dx must beat dy by this much to be "sideways"
const SETTLE_RATIO = 0.4; // fraction of the drawer's width that has to show for it to settle open
const FLICK_SPEED = 0.5; // px/ms: a fast flick settles in its direction at any distance

interface Drag {
  drawer: HTMLElement;
  scrim: HTMLElement;
  wasOpen: boolean;
  x0: number;
  y0: number;
  t0: number;
  dx: number;
  claimed: boolean;
}

function startDrag(touch: Touch): Drag | null {
  const drawer = document.getElementById('phoneDrawer');
  const scrim = document.getElementById('phoneDrawerScrim');
  if ((drawer === null) || (scrim === null)) {
    return null;
  }
  const wasOpen = phoneNav.drawerOpen;
  // closed: only from the edge, and never under an open dialog
  if (!wasOpen && ((touch.clientX > EDGE_PX) || (document.querySelector('.modal-backdrop') !== null))) {
    return null;
  }
  return { drawer, scrim, wasOpen, x0: touch.clientX, y0: touch.clientY, t0: performance.now(), dx: 0, claimed: false };
}

/** null: the gesture is not ours (vertical, or the wrong way); false: not decided yet. */
function claims(drag: Drag, dx: number, dy: number): boolean | null {
  const towardsShut = drag.wasOpen ? -dx : dx;
  if ((towardsShut < -CLAIM_PX) || (Math.abs(dy) > (CLAIM_PX * SIDEWAYS_RATIO))) {
    return null;
  }
  return (towardsShut >= CLAIM_PX) && (Math.abs(dx) >= (Math.abs(dy) * SIDEWAYS_RATIO));
}

/** How many px of the drawer show for this drag. */
function shown(drag: Drag): number {
  const width = drag.drawer.offsetWidth;
  const start = drag.wasOpen ? width : 0;
  return Math.min(width, Math.max(0, start + drag.dx));
}

function follow(drag: Drag): void {
  const width = drag.drawer.offsetWidth;
  const visible = shown(drag);
  drag.drawer.style.transform = `translateX(${visible - width}px)`;
  drag.scrim.style.opacity = String(visible / width);
}

function release(drag: Drag): void {
  for (const element of [drag.drawer, drag.scrim]) {
    element.classList.remove('dragging');
    element.style.transform = '';
    element.style.opacity = '';
  }
  const speed = drag.dx / Math.max(1, performance.now() - drag.t0);
  let open = shown(drag) > (drag.drawer.offsetWidth * SETTLE_RATIO);
  if (Math.abs(speed) > FLICK_SPEED) {
    open = (speed > 0);
  }
  setDrawerOpen(open);
}

export function installDrawerSwipe(): () => void {
  const phone = window.matchMedia(PHONE);
  let drag: Drag | null = null;
  const onStart = (event: TouchEvent): void => {
    drag = null;
    if (phone.matches && (event.touches.length === 1)) {
      drag = startDrag(event.touches[0]);
    }
  };
  const onMove = (event: TouchEvent): void => {
    if (drag === null) {
      return;
    }
    const dx = event.touches[0].clientX - drag.x0;
    const dy = event.touches[0].clientY - drag.y0;
    drag.dx = dx;
    if (!drag.claimed) {
      const claimed = claims(drag, dx, dy);
      if (claimed === null) {
        drag = null;
        return;
      }
      if (!claimed) {
        return;
      }
      drag.claimed = true;
      drag.drawer.classList.add('dragging');
      drag.scrim.classList.add('dragging');
    }
    event.preventDefault();
    follow(drag);
  };
  const onEnd = (): void => {
    const ended = drag;
    drag = null;
    if ((ended !== null) && ended.claimed) {
      release(ended);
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
