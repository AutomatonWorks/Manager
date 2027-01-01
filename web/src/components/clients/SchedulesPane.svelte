<script lang="ts">
  /* The card's Schedules tab (Ultra's renderClientSchedules and buildScheduleBar): this client's schedules, each
     with an on/off switch and delete, and the two ways to make one under them: whatever the Run tab's pickers say, or
     the staged queue without its disabled steps. Scheduling needs no client online: the whole point is that it fires later. */
  import { errorText, type ClientInfo } from '../../lib/api';
  import QueueHead from './QueueHead.svelte';
  import { isMacroPick } from '../../lib/clients/clients';
  import { board, queueOf, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { askConfirm, showMessage } from '../../lib/dialogs/dialogs.svelte';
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

  async function toggle(schedule: Schedule, input: HTMLInputElement): Promise<void> {
    input.disabled = true;
    try {
      await patchSchedule(schedule.id, { enabled: input.checked });
    } catch (error) {
      input.checked = schedule.enabled;
      await showMessage("Couldn't update the schedule", errorText(error));
    } finally {
      input.disabled = false;
    }
  }

  async function remove(schedule: Schedule): Promise<void> {
    const { days, run } = scheduleSummary(schedule);
    const question = `${client.name || client.clientId}\n${schedule.at}, ${days}\n${run}`;
    if (!(await askConfirm('Delete this schedule?', question, 'Delete schedule', 'Cancel', true))) {
      return;
    }
    try {
      await removeSchedule(schedule.id);
    } catch (error) {
      await showMessage("Couldn't delete the schedule", errorText(error));
    }
  }
</script>

<div class="client-queue client-schedules" data-testid="client-schedules">
  {#if mine.length > 0}
    <QueueHead switches schedules />
  {/if}
  {#each mine as schedule (schedule.id)}
    {@const summary = scheduleSummary(schedule)}
    <div class="queue-row" class:off={!schedule.enabled} data-testid="schedule-row">
      <span class="qs-time"><span>{schedule.at}</span></span>
      <span class="qs-days"><span>{summary.days}</span></span>
      <span class="qs-run"><span>{summary.run}</span></span>
      <span class="qs-on">
        <label class="switch" title={schedule.enabled ? 'Disable schedule' : 'Enable schedule'}>
          <input type="checkbox" aria-label="Schedule {schedule.at}, {summary.days}, {summary.run}" checked={schedule.enabled}
            onchange={(event) => void toggle(schedule, event.currentTarget)} />
          <span class="track"></span>
        </label>
      </span>
      <span class="qs-del">
        <button class="icon quiet queue-del" title="Delete this schedule" aria-label="Delete this schedule" onclick={() => void remove(schedule)}>&times;</button>
      </span>
    </div>
  {:else}
    <div class="empty">Nothing scheduled.</div>
  {/each}
</div>
<div class="queue-actions">
  <button
    class="primary"
    disabled={(client.automatons.length === 0) || (picked.pick === '') || macro}
    title={macro ? MACRO_ONLY_NOW : 'Run the current pick at a set time'}
    onclick={() => onschedule([pickedStep(picked)])}>Schedule run</button
  >
  <button disabled={queue.length === 0} title="Run the staged queue at a set time" onclick={() => onschedule($state.snapshot(queue))}>Schedule queue</button>
</div>
