<script lang="ts">
  /* The report of a client's current run, or of its last one: a section per finished step, in the order they ran.
     Read when it opens and every 2.5 s while it stays open, so a step shows up as it finishes. */
  import { onMount } from 'svelte';
  import Modal from './Modal.svelte';
  import ReportGroups from './ReportGroups.svelte';
  import RetrySteps from './RetrySteps.svelte';
  import WeeklyStats from './WeeklyStats.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { errorText, request } from '../../lib/api';
  import { historyPath, listRuns, pinRun, runLabel, type Archive, type Summary } from '../../lib/runs/report/history';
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

  let runs = $state.raw<Summary[]>([]);
  let archive = $state.raw<Archive | null>(null);
  let selected = $state('');
  let errorsOnly = $state(false);
  let stats = $state(false);
  let retrying = $state(false);
  let saving = $state(false);
  let historyError = $state('');
  let revision = 0;
  const report = $derived(selected ? archive?.report ?? null : reply?.report ?? null);
  const saved = $derived(archive?.report.runId === report?.runId ? archive : null);
  const download = $derived(historyPath(clientId, report?.runId) + '/download');
  const candidates = $derived(report?.steps?.filter((step) => step.failed && step.request) ?? []);
  const filtered = $derived(runs.filter((run) => !errorsOnly || run.steps?.some((step) => step.failed)));

  async function history(): Promise<void> {
    const token = ++revision;
    try {
      const list = await listRuns(clientId);
      if (token !== revision) {
        return;
      }
      runs = list;
      if (selected && !list.some((item) => item.runId === selected)) {
        selected = '';
        archive = null;
        reply = await fetchRunReport(clientId);
      }
      const id = selected || reply?.report?.runId;
      if (id && list.some((item) => item.runId === id)) {
        const detail = await request<Archive>(historyPath(clientId, id));
        if (token !== revision) {
          return;
        }
        archive = detail;
      }
      historyError = '';
    } catch (error) {
      if (token === revision) {
        historyError = errorText(error);
      }
    }
  }

  function choose(id: string): void {
    selected = id;
    archive = null;
    stats = false;
    void history();
  }

  async function pin(): Promise<void> {
    const target = saved;
    if (!target || saving) {
      return;
    }
    saving = true;
    try {
      await pinRun(clientId, target.report.runId, !target.pinned);
      if (target.pinned && (target.report.endedAt ?? 0) <= Date.now() / 1000 - 7 * 86400) {
        selected = '';
        archive = null;
        reply = await fetchRunReport(clientId);
      }
      await history();
    } catch (error) {
      historyError = errorText(error);
    } finally {
      saving = false;
    }
  }

  async function refresh(): Promise<void> {
    if (reading || selected || retrying || saving) {
      return;
    }
    reading = true;
    try {
      const next = await fetchRunReport(clientId);
      if (selected || retrying) {
        return;
      }
      const changed = !reply || (next.report?.runId !== reply.report?.runId) || (next.report?.endedAt !== reply.report?.endedAt);
      reply = next;
      if (changed || historyError || (next.report?.endedAt && !saved)) {
        await history();
      }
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
      <h2 id="reportTitle">{retrying ? 'Retry failed steps' : selected ? 'Saved report' : reportTitle(reply)}</h2>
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
      {#if failure && !selected}
        <p class="failure" role="status">Couldn't read the report: {failure}. Retrying automatically...</p>
      {/if}
      {#if historyError}
        <p class="failure" role="status">History unavailable: {historyError} <button onclick={() => void history()}>Retry</button></p>
      {/if}
      {#if retrying}
        <RetrySteps {clientId} steps={candidates} cancel={() => { retrying = false; }} />
      {:else}
        {#if runs.length}
          <div class="toolbar">
            <select aria-label="Report history" disabled={saving} value={selected} onchange={(event) => choose(event.currentTarget.value)}>
              <option value="">Latest report</option>
              {#each filtered as run (run.runId)}
                <option value={run.runId}>{runLabel(run)}</option>
              {/each}
            </select>
            <label><input type="checkbox" checked={errorsOnly} onchange={() => {
              errorsOnly = !errorsOnly;
              if (selected && errorsOnly && !report?.steps?.some((step) => step.failed)) { choose(''); }
            }} /> Errors only</label>
            <button aria-pressed={stats} onclick={() => { stats = !stats; }}>{stats ? 'Back to report' : 'Weekly stats'}</button>
          </div>
        {/if}
      {#if stats}
        <WeeklyStats {runs} />
      {:else if report && (report.entries.length || report.steps?.length || saved)}
        <div class="toolbar">
          {#if report.source}<span>{report.source}</span>{/if}
          {#if report.managerVersion}<span>Manager {report.managerVersion}</span>{/if}
          {#if saved}
            <button disabled={saving} title="Keep this report beyond 7 days" onclick={pin}>{saved.pinned ? 'Unpin' : 'Pin report'}</button>
            <a href={download} download>Diagnostic ZIP</a>
            {#if saved.files.some((file) => file.name === 'manager.log')}
              <a href={download + '?name=manager.log'} download>Manager log</a>
            {/if}
          {/if}
          {#if candidates.length && report.endedAt}
            <button class="primary" onclick={() => { retrying = true; }}>Retry failed</button>
          {/if}
        </div>
        {#key report.runId}
          <ReportGroups {report} files={saved?.files ?? []} {download} {errorsOnly} />
          {#if !report.entries.length && !report.steps?.length}
            <p class="nothing">This run produced no task reports.</p>
          {/if}
        {/key}
      {:else if selected && !report}
        {#if !historyError}<SkeletonRows rows={4} />{/if}
      {:else if reply !== null}
        <p class="nothing">{emptyText(reply)}</p>
      {:else if !failure}
        <SkeletonRows rows={4} />
      {/if}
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

  .toolbar {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px 12px;
    font-size: 13px;
    color: var(--dim);
    padding: 8px 0;
  }

  .toolbar:empty { display: none; }
  .toolbar a { color: var(--fg); text-underline-offset: 3px; }
  .toolbar select { flex: 1 1 240px; min-width: 0; max-width: 100%; }
  .toolbar label { display: flex; align-items: center; gap: 4px; cursor: pointer; }
  .toolbar button { font-size: 13px; }
  .toolbar .primary { margin-left: auto; }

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
