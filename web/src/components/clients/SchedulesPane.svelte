<script lang="ts">
  /* The card's Schedules tab (Ultra's renderClientSchedules and buildScheduleBar): this client's schedules, each
     with Disable / Enable and delete, and the two ways to make one under them: whatever the Run tab's pickers say, or
     the staged queue without its disabled steps. Scheduling needs no client online: the whole point is that it fires later. */
  import { errorText, type ClientInfo } from '../../lib/api';
  import { isMacroPick } from '../../lib/clients/clients';
  import { board, queueOf, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { activeSteps, MACRO_ONLY_NOW } from '../../lib/runs/queue/queueSteps';
  import { currentPick, pickedStep } from '../../lib/runs/commands/runPick';
  import { scheduleSummary, type Schedule } from '../../lib/schedule/scheduleRules';
  import { patchSchedule, removeSchedule, schedulesFor } from '../../lib/schedule/schedules.svelte';

  interface Props {
    client: ClientInfo;
    onschedule: (steps: QueueStep[]) => void;
  }

  let { client, onschedule }: Props = $props();

  const mine = $derived(schedulesFor(client.clientId));
  const picked = $derived(currentPick(client, board.selection[client.clientId] ?? {}));
  const macro = $derived(isMacroPick(picked.pick));
  const queue = $derived(activeSteps(queueOf(client.clientId)));

  async function toggle(schedule: Schedule): Promise<void> {
    try {
      await patchSchedule(schedule.id, { enabled: !schedule.enabled });
    } catch (error) {
      await showMessage("Couldn't update the schedule", errorText(error));
    }
  }

  async function remove(schedule: Schedule): Promise<void> {
    try {
      await removeSchedule(schedule.id);
    } catch (error) {
      await showMessage("Couldn't delete the schedule", errorText(error));
    }
  }
</script>

<div class="client-schedules" data-testid="client-schedules">
  {#each mine as schedule (schedule.id)}
    <div class="sched-row" class:off={!schedule.enabled} data-testid="schedule-row">
      <span class="when">{schedule.at}</span>
      <span class="info">{scheduleSummary(schedule)}</span>
      <button class="quiet" title={schedule.enabled ? "Keep it, but don't fire it" : 'Start firing this again'} onclick={() => void toggle(schedule)}
        >{schedule.enabled ? 'Disable' : 'Enable'}</button
      >
      <button class="icon quiet danger" title="Delete this schedule" aria-label="Delete this schedule" onclick={() => void remove(schedule)}>&times;</button>
    </div>
  {:else}
    <div class="empty">Nothing scheduled. Use Schedule on the Run tab.</div>
  {/each}
</div>
<div class="queue-actions">
  <button
    disabled={(client.automatons.length === 0) || (picked.pick === '') || macro}
    title={macro ? MACRO_ONLY_NOW : 'Run the current pick at a set time'}
    onclick={() => onschedule([pickedStep(picked)])}>Schedule run</button
  >
  <button disabled={queue.length === 0} title="Run the staged queue at a set time" onclick={() => onschedule($state.snapshot(queue))}>Schedule queue</button>
</div>
