<script lang="ts">
  import { live } from '../../lib/dashboard/live.svelte';
  import { dispatchRun } from '../../lib/runs/commands/runCommand';
  import { gameName, type StepInfo } from '../../lib/runs/report/runReport';
  import { retrySteps } from '../../lib/runs/report/history';
  import { closeRunReport } from '../../lib/runs/report/runReport.svelte';

  let { clientId, steps, cancel }: { clientId: string; steps: StepInfo[]; cancel: () => void } = $props();
  let selected = $state<number[]>([]);
  let sending = $state(false);
  const client = $derived(live.clients.find((item) => item.clientId === clientId));
  const requests = $derived(retrySteps(steps, selected));
  const unavailable = $derived(!client?.online ? 'PC offline' : client.run?.state === 'running' ? 'Run in progress' : '');

  async function retry(): Promise<void> {
    if (sending || unavailable || !requests.length) {
      return;
    }
    sending = true;
    try {
      if (await dispatchRun(clientId, requests, '', true)) {
        closeRunReport();
      }
    } finally {
      sending = false;
    }
  }
</script>

{#each steps as step (step.step)}
  <label>
    <input type="checkbox" value={step.step} bind:group={selected} disabled={sending} />
    <span><strong>{step.step}. {gameName(step.automaton)}</strong> {step.account}</span>
    <span class="mode">{step.mode}</span>
    {#if step.reason}<span class="reason">{step.reason}</span>{/if}
  </label>
{/each}
<div class="notes">
  <p>Steps restart from the beginning. Your queue stays unchanged.</p>
  <p>Games stay open and the PC stays awake.</p>
</div>
<div class="actions">
  {#if unavailable}<span>{unavailable}</span>{/if}
  <button onclick={cancel} disabled={sending}>Cancel</button>
  <button class="primary" onclick={retry} disabled={sending || !!unavailable || !requests.length}>
    Retry selected ({requests.length})
  </button>
</div>

<style>
  label {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) minmax(0, 40%);
    align-items: baseline;
    gap: 2px 10px;
    padding: 8px;
    border-top: 1px solid var(--line);
    font-size: 14px;
    overflow-wrap: anywhere;
    cursor: pointer;
  }

  label:first-of-type { border-top: 0; }
  label:has(:checked) { background: var(--accent-bg); }

  @media (hover: hover) {
    label:not(:has(:checked)):hover { background: var(--panel2); }
  }

  input { margin: 4px 0 0; align-self: start; }
  .mode { text-align: right; }
  .mode, .notes, .reason, .actions span { font-size: 13px; }
  .mode, .notes { color: var(--dim); }
  .reason { grid-column: 2 / -1; color: var(--urgent); }
  .notes { padding: 10px 0; border-top: 1px solid var(--line); }
  p { margin: 0; }
  .actions { display: flex; flex-wrap: wrap; justify-content: flex-end; align-items: center; gap: 8px; }

  @container (max-width: 440px) {
    label { grid-template-columns: auto minmax(0, 1fr); }
    .mode { grid-column: 2; text-align: left; }
  }
</style>
