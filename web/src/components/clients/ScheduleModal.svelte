<script lang="ts">
  /* Schedule (Ultra's #schedModal): the steps a Run would send, stored with the schedule so editing the card's queue
     later leaves it alone; still a draft here, so each step can be changed and reordered. Then the time, the days
     (none picked means every day) and whether to wake the PC first. */
  import { untrack } from 'svelte';
  import { SvelteSet } from 'svelte/reactivity';
  import Modal from '../modal/Modal.svelte';
  import QueueHead from './QueueHead.svelte';
  import StepRow from './StepRow.svelte';
  import { errorText, type ClientInfo } from '../../lib/api';
  import type { StageOpen, StageTarget } from '../../lib/clients/clients';
  import type { QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { shake } from '../../lib/motion/feedback';
  import { hasSeveralAccounts } from '../../lib/clients/accountLists.svelte';
  import { endsBlock, entryOf, moveStep, queueProblem, stepsToSend } from '../../lib/runs/queue/queueSteps';
  import { StepKeys } from '../../lib/runs/queue/stepKeys';
  import { DAYS, scheduleBody } from '../../lib/schedule/scheduleRules';
  import { addSchedule } from '../../lib/schedule/schedules.svelte';

  interface Props {
    client: ClientInfo;
    initialSteps: QueueStep[];
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
    onclose: () => void;
  }

  let { client, initialSteps, onstage, onclose }: Props = $props();

  const DEFAULT_TIME = '05:00';

  let steps = $state(untrack(() => initialSteps.slice()));
  const stepKeys = new StepKeys();
  const keys = $derived(stepKeys.of(steps));
  let at = $state(DEFAULT_TIME);
  const days = new SvelteSet<number>();
  let wake = $state(true);
  let saving = $state(false);
  let noTime = $state(false);
  let saveError = $state('');
  let atInput: HTMLInputElement;

  const host = $derived(client.name || client.clientId);
  const everyDay = $derived((days.size === 0) || (days.size === DAYS.length));
  const problem = $derived(queueProblem(steps, client.automatons, (automaton) => hasSeveralAccounts(client.clientId, automaton)));

  function toggleDay(day: number): void {
    if (days.has(day)) {
      days.delete(day);
    } else {
      days.add(day);
    }
  }

  function move(from: number, to: number): void {
    if ((to >= 0) && (to < steps.length)) {
      stepKeys.move(from, to);
      steps = moveStep(steps, from, to);
    }
  }

  async function save(): Promise<void> {
    if (!/^\d{2}:\d{2}$/.test(at)) {
      noTime = true;
      shake(atInput);
      return;
    }
    saving = true;
    saveError = '';
    try {
      await addSchedule(scheduleBody(client.clientId, stepsToSend($state.snapshot(steps), client.automatons), at, days, wake));
      onclose();
    } catch (error) {
      // fetch rejects with a TypeError whose text differs per browser and names no cause
      saveError = error instanceof TypeError ? "Couldn't reach the manager." : errorText(error);
    } finally {
      saving = false;
    }
  }
</script>

<Modal id="schedModal" titleId="schedModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="schedModalTitle">Schedule: {host}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="client-queue" id="schedModalWhat" role="group" aria-label="What runs">
      <QueueHead />
      {#each steps as step, index (keys[index])}
        <StepRow
          clientId={client.clientId}
          online={client.online}
          rowKey={keys[index]}
          {step}
          index={index + 1}
          number={index + 1}
          last={index === (steps.length - 1)}
          endsBlock={endsBlock(steps, index)}
          entry={entryOf(step, client.automatons)}
          onchange={(next) => (steps[index] = next)}
          onmove={move}
          {onstage}
        />
      {/each}
    </div>
    {#if problem}<p class="sub">{problem}</p>{/if}
    <div class="sched-line">
      <div>
        <label for="schedModalAt">Time</label>
        <small id="schedModalClock">Manager clock</small>
      </div>
      <input type="time" id="schedModalAt" aria-describedby="schedModalClock" aria-invalid={noTime} oninput={() => (noTime = false)} bind:this={atInput} bind:value={at} />
    </div>
    {#if noTime}<p class="rem-error" role="alert">Pick a time first.</p>{/if}
    <div class="field" role="group" aria-labelledby="schedModalRepeat">
      <div class="sched-line">
        <span id="schedModalRepeat">Repeat</span>
        <button type="button" class="daychip" class:on={everyDay} aria-pressed={everyDay} onclick={() => days.clear()}>Every day</button>
      </div>
      <div class="sched-days" id="schedModalDays">
        {#each DAYS as label, day (label)}
          <button type="button" class="daychip" class:on={days.has(day)} aria-pressed={days.has(day)} onclick={() => toggleDay(day)}>{label}</button>
        {/each}
      </div>
    </div>
    <div class="settings-row sched-wake">
      <div>
        <div>Wake the PC first</div>
        <div class="desc">Use Wake-on-LAN if the PC is offline.</div>
      </div>
      <label class="switch"><input type="checkbox" id="schedModalWake" aria-label="Wake the PC first" bind:checked={wake} /><span class="track"></span></label>
    </div>
  </div>
  {#snippet foot()}
    {#if saveError}<p class="rem-error sched-save-error" role="alert">Couldn't save the schedule: {saveError}</p>{/if}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving || (problem !== '')} title={problem || undefined} onclick={() => void save()}>Schedule</button>
  {/snippet}
</Modal>
