<script lang="ts">
  /* Up / down for one row of a list that is also reordered by dragging (lib/motion/listDrag.ts). */
  import ArrowButton from './ArrowButton.svelte';
  import { slideList } from '../../lib/motion/listDrag';

  interface Props {
    /** what moves, for the buttons' labels */
    label: string;
    first: boolean;
    last: boolean;
    onmove: (delta: number) => void;
  }

  let { label, first, last, onmove }: Props = $props();

  function move(event: MouseEvent, delta: number): void {
    slideList(event.currentTarget as HTMLElement, () => onmove(delta));
  }
</script>

<span class="move-buttons">
  <ArrowButton direction="up" title="Move up" aria-label={`Move ${label} up`} disabled={first} onclick={(event) => move(event, -1)} />
  <ArrowButton direction="down" title="Move down" aria-label={`Move ${label} down`} disabled={last} onclick={(event) => move(event, 1)} />
</span>

<style>
  .move-buttons {
    display: flex;
    flex: none;
    gap: 6px;
  }
</style>
