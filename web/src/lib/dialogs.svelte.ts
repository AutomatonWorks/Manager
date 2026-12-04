/* The shared confirm / error dialog (Ultra's askConfirm / showError) and the toast. A toast auto-dismisses
   and is easy to miss, so anything that failed goes to the dialog instead. */

export interface DialogRequest {
  title: string;
  desc: string;
  okLabel: string;
  /** null: a message to acknowledge, there is nothing to cancel */
  cancelLabel: string | null;
  resolve: (ok: boolean) => void;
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
export const toastState = $state({ text: '', show: false });

let toastTimer: ReturnType<typeof setTimeout> | undefined;

function open(request: Omit<DialogRequest, 'resolve'>): Promise<boolean> {
  // a second question replaces the first, which counts as cancelled
  dialog.current?.resolve(false);
  return new Promise((resolve) => {
    dialog.current = { ...request, resolve };
  });
}

export function askConfirm(title: string, desc: string, okLabel = 'OK', cancelLabel = 'Cancel'): Promise<boolean> {
  return open({ title, desc, okLabel, cancelLabel });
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

export function toast(text: string): void {
  toastState.text = text;
  toastState.show = true;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastState.show = false;
  }, 2200);
}
