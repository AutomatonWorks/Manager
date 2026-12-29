<script lang="ts">
  /* Stand-ins for a dialog's rows while it loads: a label and its control on each. */
  import './skeleton.css';

  let { rows = 5 }: { rows?: number } = $props();
</script>

<div class="skeleton skeleton-rows" role="status" aria-label="Loading">
  {#each { length: rows }, row (row)}
    <span class="bone-line"><span class="bone"></span><span class="bone bone-value"></span></span>
  {/each}
</div>
