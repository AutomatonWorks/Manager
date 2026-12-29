<script lang="ts">
  /* Stand-ins for a section's cards until its first answer lands, laid out by the section's own grid. */
  import './skeleton.css';

  let { count, lines }: { count: number; lines: number } = $props();
</script>

{#each { length: count }, card (card)}
  <div class="card skeleton" data-testid="skeleton-card" aria-hidden="true">
    <span class="bone bone-title"></span>
    {#each { length: lines }, line (line)}
      <span class="bone-line"><span class="bone"></span><span class="bone bone-value"></span></span>
    {/each}
  </div>
{/each}
