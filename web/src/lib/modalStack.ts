/* Which dialogs are open, so Escape closes the one painted on top: the highest layer (the z-index ladder of
   styles/modals.css), and among equal layers the one opened last. */

interface OpenDialog {
  layer: number;
  order: number;
  close: () => void;
}

const openDialogs = new Set<OpenDialog>();
let opened = 0;

/** Returns the unregister function, for the dialog's teardown. */
export function registerDialog(layer: number, close: () => void): () => void {
  opened += 1;
  const entry = { layer, order: opened, close };
  openDialogs.add(entry);
  return () => {
    openDialogs.delete(entry);
  };
}

function topmost(): OpenDialog | null {
  let best: OpenDialog | null = null;
  for (const entry of openDialogs) {
    if ((best === null) || (entry.layer > best.layer) || ((entry.layer === best.layer) && (entry.order > best.order))) {
      best = entry;
    }
  }
  return best;
}

/** Returns whether a dialog was open to close. */
export function closeTopmost(): boolean {
  const top = topmost();
  if (top === null) {
    return false;
  }
  top.close();
  return true;
}

export function isTopmost(close: () => void): boolean {
  return topmost()?.close === close;
}
