<script lang="ts">
  /* The month view (Ultra's calModal): a Monday-first grid with one chip per item per day, filtered by game and by
     type, with end-day chips and projected cycles each switchable. Every filter resets when it opens. A day opens
     its expanded panel over the month, with every item of the day and the same filters. */
  import Modal from '../../modal/Modal.svelte';
  import DayPanel from '../day/DayPanel.svelte';
  import MonthFilters from './MonthFilters.svelte';
  import MonthGrid from './MonthGrid.svelte';
  import { shiftDay } from '../../../lib/calendar/day/calendarDayPanel';

  import { dayChips, filterOccurrences, monthGrid, monthOccurrences, type MonthFilter } from '../../../lib/calendar/month/calendarMonth';
  import { LOCALE } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarPayload, CalendarRow } from '../../../lib/calendar/calendarTypes';

  interface Props {
    payload: CalendarPayload;
    onedit: (row: CalendarRow) => void;
    onclose: () => void;
  }

  let { payload, onedit, onclose }: Props = $props();

  const today = new Date();
  let month = $state(new Date(today.getFullYear(), today.getMonth(), 1));
  let filter = $state<MonthFilter>({ game: '', kind: '', projected: true });
  let showEnds = $state(true);
  /** the open day's start, null with none open */
  let selected = $state<number | null>(null);

  const monthLabel = $derived(month.toLocaleString(LOCALE, { month: 'long', year: 'numeric' }));
  const grid = $derived(monthGrid(month, today));
  const occurrences = $derived(
    filterOccurrences(
      monthOccurrences(payload, month, new Date(month.getFullYear(), month.getMonth() + 1, 1)),
      filter,
    ),
  );
  const selectedChips = $derived(
    (selected === null) ? [] : dayChips(occurrences, selected, shiftDay(selected, 1), showEnds),
  );

  function shiftMonth(by: number): void {
    month = new Date(month.getFullYear(), month.getMonth() + by, 1);
  }

  /** A day stepped to past the month's edge turns the month too, so the panel always has its day's items. */
  function openDay(dayStart: number): void {
    const day = new Date(dayStart);
    if ((day.getMonth() !== month.getMonth()) || (day.getFullYear() !== month.getFullYear())) {
      month = new Date(day.getFullYear(), day.getMonth(), 1);
    }
    selected = dayStart;
  }
</script>

<Modal id="calModal" titleId="calModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="calModalTitle">Calendar</h2>
    <span class="spacer"></span>
    <MonthFilters games={payload.games} bind:filter bind:showEnds part="games" />
    <button class="icon quiet" aria-label="Previous month" title="Previous month" onclick={() => shiftMonth(-1)}>&lt;</button>
    <span class="sub cal-month-label" data-testid="cal-month">{monthLabel}</span>
    <button class="icon quiet" aria-label="Next month" title="Next month" onclick={() => shiftMonth(1)}>&gt;</button>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <MonthFilters games={payload.games} bind:filter bind:showEnds part="types" />
  <div class="modal-body">
    <MonthGrid {grid} {occurrences} {showEnds} {selected} onpick={openDay} />
  </div>
  {#if selected !== null}
    <DayPanel
      dayStart={selected}
      chips={selectedChips}
      {payload}
      onstep={openDay}
      {onedit}
      onclose={() => (selected = null)}
    />
  {/if}
</Modal>
