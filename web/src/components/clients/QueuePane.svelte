<script lang="ts">
  /* The card's Queue tab (Ultra's clients/queue.js): the staged steps and the two buttons under them. The queue is
     kept on the manager (dashboardState), so it is the same on every device. */
  import QueueHead from './QueueHead.svelte';
  import StepRow from './StepRow.svelte';
  import type { ClientInfo } from '../../lib/api';
  import type { StageOpen, StageTarget } from '../../lib/clients/clients';
  import { queueOf, setQueue, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { finishConfirmation } from '../../lib/runs/commands/finish';
  import { hasSeveralAccounts } from '../../lib/clients/accountCounts.svelte';
  import {
    activeSteps,
    endsBlock,
    entryOf,
    isLastStep,
    moveStep,
    queueProblem,
    removeStep,
    replaceStep,
    stepNumber,
    stepsToSend,
    toggleStep,
  } from '../../lib/runs/queue/queueSteps';
  import { StepKeys } from '../../lib/runs/queue/stepKeys';
  import { dispatchRun } from '../../lib/runs/commands/runCommand';

  interface Props {
    client: ClientInfo;
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
  }

  let { client, onstage }: Props = $props();

  let boxEl: HTMLDivElement;
  const stepKeys = new StepKeys();

  const steps = $derived(queueOf(client.clientId));
  const keys = $derived(stepKeys.of(steps));
  const host = $derived(client.name || client.clientId);
  const problem = $derived(queueProblem(steps, client.automatons, (automaton) => hasSeveralAccounts(client.clientId, automaton)));

  // Always the LIVE queue: every poll replaces it, so a slow edit (the stage picker is a whole modal) would
  // otherwise be written into a list nothing reads any more.
  function change(index: number, next: QueueStep): void {
    setQueue(client.clientId, replaceStep(queueOf(client.clientId), index, next));
  }

  function toggle(index: number): void {
    setQueue(client.clientId, toggleStep(queueOf(client.clientId), index));
  }

  function remove(index: number): void {
    stepKeys.remove(index);
    setQueue(client.clientId, removeStep(queueOf(client.clientId), index));
  }

  function move(from: number, to: number): void {
    const live = queueOf(client.clientId);
    if ((to < 0) || (to >= live.length)) {
      return;
    }
    stepKeys.move(from, to);
    setQueue(client.clientId, moveStep(live, from, to));
    // so the keyboard follows the step it just moved
    requestAnimationFrame(() => {
      const row = boxEl.querySelectorAll(':scope > .queue-row:not([inert])')[to];
      (row?.firstElementChild as HTMLElement | null)?.focus();
    });
  }

  function runQueue(): void {
    const sent = stepsToSend($state.snapshot(queueOf(client.clientId)), client.automatons);
    void dispatchRun(client.clientId, sent, finishConfirmation(sent, host));
  }
</script>

<div class="client-queue" bind:this={boxEl} data-testid="client-queue">
  {#if steps.length === 0}
    <div class="empty">Nothing queued. Stage runs with + Queue.</div>
  {:else}
    <QueueHead switches />
    {#each steps as step, index (keys[index])}
      <StepRow
        clientId={client.clientId}
        online={client.online}
        rowKey={keys[index]}
        {step}
        index={index + 1}
        number={stepNumber(steps, index)}
        last={isLastStep(steps, index)}
        endsBlock={endsBlock(steps, index)}
        entry={entryOf(step, client.automatons)}
        onchange={(next) => change(index, next)}
        ontoggle={() => toggle(index)}
        ondelete={() => remove(index)}
        onmove={move}
        {onstage}
      />
    {/each}
    <div class="queue-actions">
      <button class="primary" disabled={(!client.online) || (problem !== '')} title={problem || undefined} onclick={runQueue}
        >Run queue ({activeSteps(steps).length})</button
      >
      <button class="quiet" onclick={() => setQueue(client.clientId, [])}>Clear</button>
      {#if problem}<span class="sub">{problem}</span>{/if}
    </div>
  {/if}
</div>
