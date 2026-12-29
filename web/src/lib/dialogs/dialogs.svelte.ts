/* The shared confirm / error dialog (Ultra's askConfirm / showError / openAlert), the text input (askInput) and the
   toasts. A toast auto-dismisses and is easy to miss, so anything that failed goes to the dialog instead. */

export interface DialogRequest {
  title: string;
  desc: string;
  okLabel: string;
  /** null: a message to acknowledge, there is nothing to cancel */
  cancelLabel: string | null;
  /** something in progress: a spinner and no OK yet, until alertUpdate says it is done */
  busy: boolean;
  /** the OK button in the danger colour, for a question whose answer cannot be taken back */
  danger?: boolean;
  resolve: (ok: boolean) => void;
}

export interface InputRequest {
  title: string;
  desc: string;
  value: string;
  /** hex only, grouped XX:XX:XX:XX:XX:XX as it is typed */
  mac: boolean;
  resolve: (value: string | null) => void;
}

export interface PickOption {
  value: string;
  label: string;
}

/** A list of buttons, one per choice (Ultra's askPick): pressing one IS the confirmation. */
export interface PickRequest {
  title: string;
  desc: string;
  options: PickOption[];
  resolve: (value: string | null) => void;
}

export const dialog = $state<{ current: DialogRequest | null }>({ current: null });
export const pickDialog = $state<{ current: PickRequest | null }>({ current: null });
export const inputDialog = $state<{ current: InputRequest | null }>({ current: null });
/** newest first; held while the pointer is on them, when none of them expires */
export const toasts = $state<{ list: { id: number; text: string }[]; held: boolean }>({ list: [], held: false });

const TOAST_MS = 2200;
const MAX_TOASTS = 3;
const toastTimers: Record<number, ReturnType<typeof setTimeout>> = {};
let toastCount = 0;

function open(request: Omit<DialogRequest, 'resolve' | 'busy'>): Promise<boolean> {
  // a second question replaces the first, which counts as cancelled
  dialog.current?.resolve(false);
  return new Promise((resolve) => {
    dialog.current = { ...request, busy: false, resolve };
  });
}

/** A status with no question and no promise, for something already under way: with busy, a spinner and no OK until
    alertUpdate turns it into an ordinary message. One dialog, not one that closes and a second that opens. Returns
    the dialog, which is still the one showing while `dialog.current` is it. */
export function openAlert(title: string, desc: string, busy: boolean): DialogRequest {
  dialog.current?.resolve(false);
  dialog.current = { title, desc, okLabel: 'OK', cancelLabel: null, busy, resolve: () => {} };
  return dialog.current;
}

/** null leaves the title or the text as it is; busy undefined leaves the spinner as it is. */
export function alertUpdate(title: string | null, desc: string | null, busy?: boolean): void {
  const current = dialog.current;
  if (current === null) {
    return;
  }
  if (title !== null) {
    current.title = title;
  }
  if (desc !== null) {
    current.desc = desc;
  }
  if (busy !== undefined) {
    current.busy = busy;
  }
}

/** The text typed, or null when cancelled. */
export function askInput(title: string, desc: string, value: string, { mac = false } = {}): Promise<string | null> {
  inputDialog.current?.resolve(null);
  return new Promise((resolve) => {
    inputDialog.current = { title, desc, value, mac, resolve };
  });
}

export function closeInput(value: string | null): void {
  const current = inputDialog.current;
  inputDialog.current = null;
  current?.resolve(value);
}

/** What the MAC field turns any typing or paste into (dashes, lowercase, no separators): a well-formed MAC, not a
    string the packet build refuses. */
export function macTyped(text: string): string {
  const hex = text.toUpperCase().replace(/[^0-9A-F]/g, '').slice(0, 12);
  return hex.match(/.{1,2}/g)?.join(':') ?? '';
}

export function askConfirm(title: string, desc: string, okLabel = 'OK', cancelLabel = 'Cancel', danger = false): Promise<boolean> {
  return open({ title, desc, okLabel, cancelLabel, danger });
}

export async function showMessage(title: string, message: string): Promise<void> {
  await open({ title, desc: message, okLabel: 'OK', cancelLabel: null });
}

/** The value picked, or null when cancelled. */
export function askPick(title: string, desc: string, options: PickOption[]): Promise<string | null> {
  pickDialog.current?.resolve(null);
  return new Promise((resolve) => {
    pickDialog.current = { title, desc, options, resolve };
  });
}

export function closePick(value: string | null): void {
  const current = pickDialog.current;
  pickDialog.current = null;
  current?.resolve(value);
}

export function closeDialog(ok: boolean): void {
  const current = dialog.current;
  dialog.current = null;
  current?.resolve(ok);
}

function expireToast(id: number): void {
  toastTimers[id] = setTimeout(() => {
    delete toastTimers[id];
    toasts.list = toasts.list.filter((entry) => entry.id !== id);
  }, TOAST_MS);
}

export function toast(text: string): void {
  toastCount += 1;
  toasts.list = [{ id: toastCount, text }, ...toasts.list].slice(0, MAX_TOASTS);
  if (!toasts.held) {
    expireToast(toastCount);
  }
}

export function holdToasts(): void {
  toasts.held = true;
  for (const [id, timer] of Object.entries(toastTimers)) {
    clearTimeout(timer);
    delete toastTimers[Number(id)];
  }
}

export function releaseToasts(): void {
  toasts.held = false;
  toasts.list.forEach((entry) => expireToast(entry.id));
}
