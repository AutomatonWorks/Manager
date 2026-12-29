<script lang="ts">
  /* The dots at the start of a row, which drag it (lib/motion/listDrag.ts). DragName makes the row's name do it too. */
  import DragDots from './DragDots.svelte';
  import { startListDrag } from '../../lib/motion/listDrag';

  let { onmove }: { onmove: (from: number, to: number) => void } = $props();
</script>

<span
  class="drag-grip"
  data-testid="drag-grip"
  role="presentation"
  title="Drag to reorder"
  onpointerdown={(event) => startListDrag(event, event.currentTarget, onmove)}><DragDots /></span
>
