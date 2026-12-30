<script lang="ts">
  /* The report of a client's current run, or of its last one: a section per finished step, in the order they ran.
     Read when it opens and every 2.5 s while it stays open, so a step shows up as it finishes. */
  import { onMount } from 'svelte';
  import Modal from './Modal.svelte';
  import RunReportEntry from './RunReportEntry.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { errorText } from '../../lib/api';
  import { closeRunReport } from '../../lib/runs/report/runReport.svelte';
  import {
    emptyText, fetchRunReport, reportCount, reportProblems, reportTitle, reportWhen, type RunReportReply,
  } from '../../lib/runs/report/runReport';

  let { clientId }: { clientId: string } = $props();

  const REFRESH_MS = 2500;

  // null until the first answer
  let reply = $state.raw<RunReportReply | null>(null);
  let failure = $state('');
  let reading = false;

  const report = $derived(reply?.report ?? null);

  async function refresh(): Promise<void> {
    if (reading) {
      return;
    }
    reading = true;
    try {
      reply = await fetchRunReport(clientId);
      failure = '';
    } catch (error) {
      failure = errorText(error);
    } finally {
      reading = false;
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), REFRESH_MS);
    return () => clearInterval(timer);
  });
</script>

<Modal id="reportModal" titleId="reportTitle" onclose={closeRunReport}>
  {#snippet head()}
    <div class="title">
      <h2 id="reportTitle">{reportTitle(reply)}</h2>
      {#if report !== null}
        <div class="facts">
          <span>{reportWhen(report)}</span>
          <span>{reportCount(report)}</span>
          {#each reportProblems(report) as problem (problem)}
            <span class="problem">{problem}</span>
          {/each}
        </div>
      {/if}
    </div>
    <button class="icon quiet" aria-label="Close" onclick={closeRunReport}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="report">
      {#if failure}
        <p class="failure" role="status">Couldn't read the report: {failure}. Retrying automatically...</p>
      {/if}
      {#if (report !== null) && (report.entries.length > 0)}
        {#each report.entries as entry, index (`${report.runId}/${index}`)}
          <RunReportEntry {entry} />
        {/each}
      {:else if reply !== null}
        <p class="nothing">{emptyText(reply)}</p>
      {:else if !failure}
        <SkeletonRows rows={4} />
      {/if}
    </div>
  </div>
</Modal>

<style>
  :global(#reportModal .modal) {
    max-width: 720px;
  }

  :global(#reportModal .modal-head) {
    align-items: flex-start;
  }

  :global(#reportModal .modal-body) {
    padding-top: 0;
  }

  .title {
    flex: 1;
    min-width: 0;
  }

  .facts {
    display: flex;
    flex-wrap: wrap;
    gap: 0 16px;
    margin-top: 2px;
    color: var(--dim);
    font-size: 13px;
  }

  .problem,
  .failure {
    color: var(--urgent);
  }

  .report {
    container-type: inline-size;
  }

  .failure,
  .nothing {
    margin: 0;
    padding: 8px 0;
    overflow-wrap: anywhere;
  }

  .nothing {
    color: var(--dim);
  }
</style>
