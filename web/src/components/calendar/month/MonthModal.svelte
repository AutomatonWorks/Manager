<script lang="ts">
  /* The month view (Ultra's calModal): a Monday-first grid with one chip per item per day, filtered by game and by
     type, with end dates and projected cycles each switchable. A phone shows dots instead of names until Names is
     checked. Every filter resets when it opens. A day opens its expanded panel over the month, with every item of
     the day and the same filters. */
  import { MediaQuery } from 'svelte/reactivity';
  import Icon from '../../icons/Icon.svelte';
  import Modal from '../../modal/Modal.svelte';
  import DayPanel from '../day/DayPanel.svelte';
  import MonthFilters from './MonthFilters.svelte';
  import MonthGameFilter from './MonthGameFilter.svelte';
  import MonthGrid from './MonthGrid.svelte';
  import { shiftDay } from '../../../lib/calendar/day/calendarDayPanel';

  import { dayChips, filterOccurrences, monthGrid, monthOccurrences, type MonthFilter } from '../../../lib/calendar/month/calendarMonth';
  import { LOCALE } from '../../../lib/calendar/rows/calendarRows';
  import { PHONE } from '../../../lib/mobile/phoneNav.svelte';
  import type { CalendarPayload, CalendarRow } from '../../../lib/calendar/calendarTypes';

  interface Props {
    payload: CalendarPayload;
    onedit: (row: CalendarRow) => void;
    onclose: () => void;
  }

  let { payload, onedit, onclose }: Props = $props();

  const today = new Date();
  const thisMonth = new Date(today.getFullYear(), today.getMonth(), 1);
  const phone = new MediaQuery(PHONE);
  /** too narrow for the longest month name beside the buttons */
  const narrow = new MediaQuery('(max-width: 379px)');

  let month = $state(thisMonth);
  let filter = $state<MonthFilter>({ game: '', kind: '', projected: true });
  let showEnds = $state(true);
  let showNames = $state(false);
  /** the open day's start, null with none open */
  let selected = $state<number | null>(null);

  const monthLabel = $derived(month.toLocaleString(LOCALE, { month: narrow.current ? 'short' : 'long', year: 'numeric' }));
  const grid = $derived(monthGrid(month, today));
  const allOccurrences = $derived(monthOccurrences(payload, month, new Date(month.getFullYear(), month.getMonth() + 1, 1)));
  const occurrences = $derived(filterOccurrences(allOccurrences, filter));
  const selectedChips = $derived(
    (selected === null) ? [] : dayChips(occurrences, selected, shiftDay(selected, 1), showEnds),
  );
  const selectedHasItems = $derived(
    (selected !== null) && (dayChips(allOccurrences, selected, shiftDay(selected, 1), true).length > 0),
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
    <span id="calModalTitle" hidden>Calendar</span>
    <button class="icon cal-nav" aria-label="Previous month" title="Previous month" onclick={() => shiftMonth(-1)}
      ><Icon glyph="chevronLeft" size="16px" /></button
    >
    <h2 class="cal-month-label" data-testid="cal-month">{monthLabel}</h2>
    <button class="icon cal-nav" aria-label="Next month" title="Next month" onclick={() => shiftMonth(1)}
      ><Icon glyph="chevron" size="16px" /></button
    >
    <button class="cal-nav" onclick={() => (month = thisMonth)}>Today</button>
    <span class="spacer"></span>
    <MonthGameFilter games={payload.games} bind:filter />
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <MonthFilters bind:filter bind:showEnds bind:showNames phone={phone.current} />
  <div class="modal-body">
    <MonthGrid {grid} {occurrences} {showEnds} compact={phone.current && !showNames} {selected} onpick={openDay} />
  </div>
  {#if selected !== null}
    <DayPanel
      dayStart={selected}
      chips={selectedChips}
      {payload}
      bind:filter
      {showEnds}
      hasItems={selectedHasItems}
      onstep={openDay}
      {onedit}
      onclose={() => (selected = null)}
    />
  {/if}
</Modal>
