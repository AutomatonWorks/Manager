/* The one dimmed layer behind every modal (components/modal/ModalScrim.svelte). However many are open, the page is
   dimmed once; a modal with another over it is dimmed itself (.covered in styles/modals.css). */

interface OpenModal {
  id: number;
  layer: number;
}

const open = $state<{ list: OpenModal[] }>({ list: [] });
let opened = 0;

export function modalOpened(layer: number): number {
  opened += 1;
  open.list.push({ id: opened, layer });
  return opened;
}

export function modalClosed(id: number): void {
  open.list = open.list.filter((modal) => modal.id !== id);
}

export function anyModalOpen(): boolean {
  return open.list.length > 0;
}

/** Whether another modal is painted over this one: a higher layer, or the same one opened later. */
export function isCovered(id: number): boolean {
  const own = open.list.find((modal) => modal.id === id);
  return (own !== undefined) && open.list.some((modal) => (modal.layer > own.layer) || ((modal.layer === own.layer) && (modal.id > own.id)));
}
