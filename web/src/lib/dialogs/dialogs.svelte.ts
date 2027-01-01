/* The shared confirm / error dialog (Ultra's askConfirm / showError / openAlert) and the MAC field (askMac). There are
   no toasts: they go away unread, far from where the user is looking. What happened shows on the thing it happened to,
   and a failure with no such place goes to the dialog. */

/** A time on a line of its own under the text: what it measures on the left, the time on the right. */
export interface DialogTiming {
  label: string;
  time: string;
}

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
  /** a warning under the text, in amber */
  notice?: string | null;
  /** the address a wake packet went to, on a line of its own above the timing */
  targetMac?: string | null;
  timing?: DialogTiming | null;
  resolve: (ok: boolean) => void;
}

export interface InputRequest {
  host: string;
  /** the MAC the PC itself reports, '' before any */
  reported: string;
  /** the override already set, '' without one */
  value: string;
  resolve: (value: string | null) => void;
}

export interface PickOption {
  value: string;
  label: string;
  /** what pressing the row does, on its right */
  action: string;
  danger?: boolean;
}

/** A list of rows, one per choice (Ultra's askPick): pressing one IS the confirmation. */
export interface PickRequest {
  title: string;
  host: string;
  options: PickOption[];
  resolve: (value: string | null) => void;
}

export const dialog = $state<{ current: DialogRequest | null }>({ current: null });
export const pickDialog = $state<{ current: PickRequest | null }>({ current: null });
export const inputDialog = $state<{ current: InputRequest | null }>({ current: null });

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
export function openAlert(title: string, desc: string, busy: boolean, timing: DialogTiming | null = null): DialogRequest {
  dialog.current?.resolve(false);
  dialog.current = { title, desc, okLabel: 'OK', cancelLabel: null, busy, timing, resolve: () => {} };
  return dialog.current;
}

/** null leaves the title or the text as it is; busy undefined leaves the spinner as it is. The timing and
    the target MAC are always replaced, so a failure that gives none removes them. */
export function alertUpdate(
  title: string | null,
  desc: string | null,
  busy?: boolean,
  timing: DialogTiming | null = null,
  targetMac: string | null = null,
): void {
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
  current.timing = timing;
  current.targetMac = targetMac;
}

/** The MAC typed, '' to use the one the PC reports, or null when cancelled. */
export function askMac(host: string, reported: string, value: string): Promise<string | null> {
  inputDialog.current?.resolve(null);
  return new Promise((resolve) => {
    inputDialog.current = { host, reported, value, resolve };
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

/** Takes what macTyped returns. Empty is fine: it clears the override. */
export function macIncomplete(mac: string): boolean {
  return (mac !== '') && (mac.length < 'XX:XX:XX:XX:XX:XX'.length);
}

export function askConfirm(
  title: string,
  desc: string,
  okLabel = 'OK',
  cancelLabel = 'Cancel',
  danger = false,
  notice: string | null = null,
): Promise<boolean> {
  return open({ title, desc, okLabel, cancelLabel, danger, notice });
}

export async function showMessage(title: string, message: string): Promise<void> {
  await open({ title, desc: message, okLabel: 'OK', cancelLabel: null });
}

/** The value picked, or null when cancelled. */
export function askPick(title: string, host: string, options: PickOption[]): Promise<string | null> {
  pickDialog.current?.resolve(null);
  return new Promise((resolve) => {
    pickDialog.current = { title, host, options, resolve };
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
