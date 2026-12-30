<script lang="ts">
  /* Opens the report of this PC's current run, or of its last one. It works with the PC off: a queue can end in sleep. */
  import Icon from '../icons/Icon.svelte';
  import { openRunReport } from '../../lib/runs/report/runReport.svelte';

  let { clientId }: { clientId: string } = $props();
</script>

<button class="btn-report" onclick={() => openRunReport(clientId)}><Icon glyph="report" size="16px" />Report</button>

<style>
  .btn-report {
    display: inline-flex;
    align-items: center;
    gap: 7px;
  }
</style>
