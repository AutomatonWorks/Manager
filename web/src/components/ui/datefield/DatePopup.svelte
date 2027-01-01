<script lang="ts" module>
  import { errorBarHeight } from '../../../lib/dialogs/errorBar';

  /* One floating popup at a time: opening one closes whichever other was open. */
  let closeCurrent: (() => void) | null = null;

  const EDGE = 8;
  const GAP = 4;

  function place(anchor: HTMLElement, panel: HTMLElement): void {
    const anchorBox = anchor.getBoundingClientRect();
    // the laid-out size: the box on screen is still growing
    const panelBox = { width: panel.offsetWidth, height: panel.offsetHeight };
    const spaceBelow = window.innerHeight - anchorBox.bottom;
    const coveredTop = errorBarHeight();
    const below = (spaceBelow >= (panelBox.height + EDGE)) || (spaceBelow >= (anchorBox.top - coveredTop));
    const wanted = below ? (anchorBox.bottom + GAP) : (anchorBox.top - panelBox.height - GAP);
    // taller than either side: over the anchor rather than past the screen's edge
    const top = Math.min(wanted, window.innerHeight - panelBox.height - EDGE);
    const centred = (anchorBox.left + (anchorBox.width / 2)) - (panelBox.width / 2);
    const left = Math.max(EDGE, Math.min(centred, document.documentElement.clientWidth - panelBox.width - EDGE));
    panel.style.top = `${Math.max(coveredTop + EDGE, top)}px`;
    panel.style.left = `${left}px`;
    panel.style.transformOrigin = below ? 'top' : 'bottom';
  }

  /** Out in <body>, the panel is not removed along with a parent that goes while it is open. */
  function inBody(node: HTMLElement): () => void {
    document.body.append(node);
    return () => node.remove();
  }
</script>

<script lang="ts">
  /* A floating panel portalled to <body>, so a modal's own scroll area can never clip or drag it along. Closes on
     a press outside it and its anchor, and on Escape (which must not also reach the dialog underneath). */
  import { onMount, type Snippet } from 'svelte';
  import { pop } from '../../../lib/motion/transitions';

  interface Props {
    anchor: HTMLElement;
    cls: string;
    onclose: () => void;
    children: Snippet;
  }

  let { anchor, cls, onclose, children }: Props = $props();

  let panel: HTMLDivElement;

  onMount(() => {
    place(anchor, panel);
    const previous = closeCurrent;
    closeCurrent = onclose;
    previous?.();

    const onOutside = (event: PointerEvent): void => {
      const target = event.target as Node;
      if (!panel.contains(target) && !anchor.contains(target)) {
        onclose();
      }
    };
    const onKey = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onclose();
      }
    };
    // capture: the press must be seen before the anchor's own click would reopen what this just closed
    document.addEventListener('pointerdown', onOutside, true);
    document.addEventListener('keydown', onKey, true);
    return () => {
      document.removeEventListener('pointerdown', onOutside, true);
      document.removeEventListener('keydown', onKey, true);
      if (closeCurrent === onclose) {
        closeCurrent = null;
      }
    };
  });
</script>

<!-- mousedown is cancelled so a press on a cell never moves focus off the field it belongs to -->
<div class="datefield-popup {cls}" bind:this={panel} {@attach inBody} role="presentation" transition:pop|global onmousedown={(event) => event.preventDefault()}>
  {@render children()}
</div>
