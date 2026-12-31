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

<p>Choose the steps to run again on {client?.name}. Your queue stays unchanged.</p>
{#each steps as step (step.step)}
  <label>
    <input type="checkbox" value={step.step} bind:group={selected} disabled={sending} />
    <span><strong>{step.step}. {gameName(step.automaton)} {step.account}</strong>
      <span>{step.mode}</span>
      <span class="reason">{step.reason}</span>
    </span>
  </label>
{/each}
<p>Each selected step runs from the beginning. Games stay open and the PC stays awake.</p>
<div class="actions">
  {#if unavailable}<span>{unavailable}</span>{/if}
  <button onclick={cancel} disabled={sending}>Cancel</button>
  <button class="primary" onclick={retry} disabled={sending || !!unavailable || !requests.length}>
    Run selected ({requests.length})
  </button>
</div>

<style>
  label, .actions { display: flex; gap: 12px; align-items: center; }
  label { cursor: pointer; border-top: 1px solid var(--line); padding: 12px 4px; overflow-wrap: anywhere; }
  label:hover { background: var(--panel2); }
  span { display: block; }
  p, .reason { color: var(--dim); font-size: 13px; }
  .actions { justify-content: flex-end; flex-wrap: wrap; padding: 8px 0; }
</style>
