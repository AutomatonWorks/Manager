<script lang="ts">
  /* The modal shell every dialog uses (Ultra's .modal-backdrop markup): Escape and a swipe close the topmost
     one, a press AND release on the backdrop close it (selecting text and releasing past the edge does not),
     the first control gets focus, Tab stays inside, and focus goes back where it was on close. */
  import { onMount, type Snippet } from 'svelte';
  import { focusFirst, restoreFocus, trapTab } from '../../lib/dialogs/focusTrap';
  import { isCovered, modalClosed, modalOpened } from '../../lib/dialogs/modalCover.svelte';
  import { registerDialog } from '../../lib/dialogs/modalStack';

  interface Props {
    id: string;
    titleId: string;
    /** z-index rung: 30 for page dialogs, 60 for the shared confirm / error dialog */
    layer?: number;
    onclose: () => void;
    head: Snippet;
    children: Snippet;
    foot?: Snippet;
  }

  let { id, titleId, layer = 30, onclose, head, children, foot }: Props = $props();

  let dialogEl: HTMLDivElement;
  let downOnBackdrop = false;
  let modalId = $state(0);

  onMount(() => {
    const previous = document.activeElement;
    const unregister = registerDialog(layer, () => onclose());
    const own = modalOpened(layer);
    modalId = own;
    const timer = setTimeout(() => focusFirst(dialogEl), 30);
    return () => {
      clearTimeout(timer);
      unregister();
      modalClosed(own);
      restoreFocus(previous);
    };
  });

  function onBackdropDown(event: MouseEvent): void {
    downOnBackdrop = event.target === event.currentTarget;
  }

  function onBackdropUp(event: MouseEvent): void {
    const dismiss = downOnBackdrop && (event.target === event.currentTarget);
    downOnBackdrop = false;
    if (dismiss) {
      onclose();
    }
  }
</script>

<div class="modal-backdrop" {id} style:z-index={layer} role="presentation" onmousedown={onBackdropDown} onmouseup={onBackdropUp}>
  <div
    class="modal"
    class:covered={isCovered(modalId)}
    role="dialog"
    aria-modal="true"
    aria-labelledby={titleId}
    tabindex="-1"
    bind:this={dialogEl}
    onkeydown={(event) => trapTab(event, dialogEl)}
  >
    <div class="modal-head">{@render head()}</div>
    {@render children()}
    {#if foot}
      <div class="modal-foot">{@render foot()}</div>
    {/if}
  </div>
</div>
