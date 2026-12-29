/* One-shot answers to a press: a shake on what was refused, a pulse on what just changed elsewhere on the card. */

import { motionMs } from './transitions';

const SHAKE_MS = 260;
const PULSE_MS = 420;

export function shake(...elements: (HTMLElement | null | undefined)[]): void {
  for (const element of elements) {
    element?.animate(
      { transform: ['none', 'translateX(-4px)', 'translateX(3px)', 'translateX(-2px)', 'none'] },
      { duration: motionMs(SHAKE_MS), easing: 'ease-in-out' },
    );
  }
}

export function pulse(element: HTMLElement | null | undefined): void {
  element?.animate(
    [
      { transform: 'none' },
      { transform: 'scale(1.45)', background: 'var(--accent)', color: '#fff', offset: 0.35 },
      { transform: 'none' },
    ],
    { duration: motionMs(PULSE_MS), easing: 'ease-out' },
  );
}
