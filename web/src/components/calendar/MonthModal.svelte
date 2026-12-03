<script lang="ts">
  /* The month view (Ultra's calModal): a Monday-first grid with one chip per item per day, filtered by game and by
     type, with end-day chips and projected cycles each switchable. Every filter resets when it opens. */
  import Modal from '../modal/Modal.svelte';
  import MonthFilters from './MonthFilters.svelte';
  import {
    dayChips,
    filterOccurrences,
    GAME_TAG,
    monthGrid,
    monthOccurrences,
    type MonthFilter,
  } from '../../lib/calendarMonth';
  import { LOCALE } from '../../lib/calendarRows';
  import type { CalendarPayload } from '../../lib/calendarTypes';

  interface Props {
    payload: CalendarPayload;
    onclose: () => void;
  }

  let { payload, onclose }: Props = $props();

  const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  const today = new Date();
  let month = $state(new Date(today.getFullYear(), today.getMonth(), 1));
  let filter = $state<MonthFilter>({ game: '', kind: '', projected: true });
  let showEnds = $state(true);

  const monthLabel = $derived(month.toLocaleString(LOCALE, { month: 'long', year: 'numeric' }));
  const grid = $derived(monthGrid(month, today));
  const occurrences = $derived(
    filterOccurrences(
      monthOccurrences(payload, month, new Date(month.getFullYear(), month.getMonth() + 1, 1)),
      filter,
    ),
  );

  function shiftMonth(by: number): void {
    month = new Date(month.getFullYear(), month.getMonth() + by, 1);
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
    <div class="cal-grid">
      {#each WEEKDAYS as weekday (weekday)}
        <div class="cal-dow">{weekday}</div>
      {/each}
      {#each Array.from({ length: grid.blanks }, (_, blank) => blank) as blank (blank)}
        <div class="cal-day other"></div>
      {/each}
      {#each grid.days as day (day.day)}
        <div class="cal-day" class:today={day.today}>
          <div class="dnum">{day.day}</div>
          {#each dayChips(occurrences, day.start, day.end, showEnds) as chip (chip.occurrence.identity)}
            {@const occurrence = chip.occurrence}
            <div
              class="cal-chip g-{occurrence.game}"
              class:endchip={chip.endOnly}
              class:proj={occurrence.projected}
              class:ev={!chip.endOnly && (occurrence.kind === 'ev')}
              class:rm={!chip.endOnly && (occurrence.kind === 'rm')}
              class:ch={!chip.endOnly && (occurrence.kind === 'ch')}
              class:bn={!chip.endOnly && (occurrence.kind === 'bn')}
              class:no={!chip.endOnly && (occurrence.kind === 'no')}
              title={chip.title}
            >
              <b>{GAME_TAG[occurrence.game]}</b> {chip.label}
            </div>
          {/each}
        </div>
      {/each}
    </div>
  </div>
</Modal>
