/* Dialog focus: the first control gets focus on open, Tab stays inside, and closing hands focus back to
   whatever had it before (Ultra's ui/focus.js). */

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), ' +
  'select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

function focusables(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
    (node) => (node.offsetParent !== null) || (node === document.activeElement),
  );
}

/** The control marked data-autofocus, or the first that is not a corner icon (the X), or the dialog itself: never
    nothing, or Tab would resume from behind the modal. */
export function focusFirst(dialog: HTMLElement): void {
  const controls = focusables(dialog);
  const marked = controls.find((node) => node.dataset.autofocus !== undefined);
  const first = marked ?? controls.find((node) => !node.classList.contains('icon')) ?? dialog;
  first.focus({ preventScroll: true });
}

export function trapTab(event: KeyboardEvent, dialog: HTMLElement): void {
  if (event.key !== 'Tab') {
    return;
  }
  const items = focusables(dialog);
  if (items.length === 0) {
    return;
  }
  const first = items[0];
  const last = items[items.length - 1];
  if (event.shiftKey && ((document.activeElement === first) || !dialog.contains(document.activeElement))) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && (document.activeElement === last)) {
    event.preventDefault();
    first.focus();
  }
}

export function restoreFocus(previous: Element | null): void {
  if ((previous instanceof HTMLElement) && document.contains(previous)) {
    setTimeout(() => previous.focus({ preventScroll: true }), 0);
  }
}
