<script lang="ts">
  /* The two buttons that lead a calendar row, after its severity dot: done / not done and snooze / unsnooze.
     `hidden` keeps a button's footprint without showing it, so names stay aligned. */
  import Icon from '../../icons/Icon.svelte';
  import { markDone, snooze } from '../../../lib/calendar/calendar.svelte';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { toggleSnoozePicker } from '../../../lib/calendar/reminders/snoozePicker.svelte';

  interface Props {
    row: CalendarRow;
    showDone?: boolean;
    showSnooze?: boolean;
    /** keep the snooze button's slot even when it is not shown */
    keepSnoozeSlot?: boolean;
    disabled?: boolean;
  }

  let { row, showDone = true, showSnooze = true, keepSnoozeSlot = false, disabled = false }: Props = $props();

  const doneLabel = $derived(row.done ? 'Mark not completed' : 'Mark completed');
  const snoozeLabel = $derived(row.snoozed ? 'Unsnooze' : 'Snooze');

  function onSnooze(event: MouseEvent): void {
    if (row.snoozed) {
      void snooze(row, null);
      return;
    }
    toggleSnoozePicker(row, event.currentTarget as HTMLElement);
  }
</script>

{#if showDone}
  <button
    class="icon cal-done"
    class:active={row.done}
    {disabled}
    title={disabled ? undefined : doneLabel}
    aria-label={doneLabel}
    onclick={() => void markDone(row, !row.done)}><Icon glyph="check" size="15px" /></button
  >
{/if}
{#if showSnooze || keepSnoozeSlot}
  <button
    class="icon cal-snooze"
    class:active={row.snoozed}
    class:void={!showSnooze}
    {disabled}
    tabindex={showSnooze ? undefined : -1}
    title={disabled ? undefined : snoozeLabel}
    aria-label={snoozeLabel}
    onclick={onSnooze}><Icon glyph="snooze" size="15px" /></button
  >
{/if}
