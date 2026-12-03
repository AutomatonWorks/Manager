<script lang="ts">
  /* Stands in for a part of Ultra that is not ported yet, so the layout matches Ultra while it lands. */
  let { what, phase }: { what: string; phase: string } = $props();
</script>

<div class="empty pending-feature" data-testid="pending-feature">{what} is not ported yet ({phase}).</div>

<style>
  .pending-feature {
    color: var(--dim);
  }
</style>
