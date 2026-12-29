<script lang="ts">
  /* The sign that a row can be dragged to another place: two columns of dots. The single line of dots
     (components/notes/GripDots.svelte) means an edge that resizes. */
  const COLUMNS = [2, 8];
  const ROWS = [2, 8, 14];
</script>

<svg class="drag-dots" viewBox="0 0 10 16" width="10" height="16" fill="currentColor" aria-hidden="true">
  {#each COLUMNS as x (x)}
    {#each ROWS as y (y)}
      <circle cx={x} cy={y} r="1.5" />
    {/each}
  {/each}
</svg>
