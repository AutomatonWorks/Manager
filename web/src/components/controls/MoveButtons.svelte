<script lang="ts">
  /* Up / down for one row of a reorderable list, as Settings > Games has them. */
  interface Props {
    /** what moves, for the buttons' labels */
    label: string;
    first: boolean;
    last: boolean;
    onmove: (delta: number) => void;
  }

  let { label, first, last, onmove }: Props = $props();
</script>

<button class="icon quiet" title="Move up" aria-label={`Move ${label} up`} disabled={first} onclick={() => onmove(-1)}>&#9650;</button>
<button class="icon quiet" title="Move down" aria-label={`Move ${label} down`} disabled={last} onclick={() => onmove(1)}>&#9660;</button>
