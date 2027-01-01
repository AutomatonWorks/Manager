<script lang="ts">
  /* One item of the expanded day: a bar coloured like its chip, the full name over its type, its time on the right,
     and the done toggle of its account where done applies to this occurrence (its column stays either way, so the
     times line up). Clicking it opens the item modal; a banner window has none. */
  import LeadButtons from '../agenda/LeadButtons.svelte';
  import { chipTime, kindLabel } from '../../../lib/calendar/day/calendarDayPanel';
  import type { DayChip } from '../../../lib/calendar/month/calendarMonth';
  import { editTarget } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';

  interface Props {
    chip: DayChip;
    /** the account's row to tick done from here; null where done does not apply */
    doneRow: CalendarRow | null;
    onedit: (row: CalendarRow) => void;
  }

  let { chip, doneRow, onedit }: Props = $props();

  const occurrence = $derived(chip.occurrence);
  const row = $derived(doneRow ?? occurrence.row);
  const when = $derived(chipTime(chip));
</script>

{#snippet text()}
  <span class="cal-day-text">
    <span class="cal-day-name">{occurrence.name}</span>
    <span class="cal-day-kind">
      {kindLabel(occurrence.kind)}
      {#if occurrence.projected}
        <span class="cal-day-proj">Projected</span>
      {/if}
    </span>
  </span>
  <span class="cal-day-when">
    {#if when.label !== ''}
      <span class="cal-day-when-label">{when.label}</span>
    {/if}
    <span class="cal-day-time">{when.time}</span>
  </span>
{/snippet}

<div class="cal-day-item" class:done={doneRow?.done} data-testid="cal-day-item">
  <span class="cal-day-bar k-{occurrence.kind}" class:endchip={chip.endOnly}></span>
  {#if row === null}
    <div class="cal-day-main">{@render text()}</div>
  {:else}
    <button type="button" class="cal-day-main" title="Edit item" onclick={() => onedit(editTarget(row))}>{@render text()}</button>
  {/if}
  <div class="cal-day-tick">
    {#if doneRow !== null}
      <LeadButtons row={doneRow} showSnooze={false} />
    {/if}
  </div>
</div>
