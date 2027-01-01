<script lang="ts">
  /* The month grid, Monday first. On a desktop it fills the modal: the weeks share its height, and a hidden
     probe chip measures one chip's pitch (height plus gap) for every cell to work out how many of its chips fit. */
  import { MediaQuery } from 'svelte/reactivity';
  import MonthDayCell from './MonthDayCell.svelte';
  import { dayChips, type GridDay, type Occurrence } from '../../../lib/calendar/month/calendarMonth';
  import { DESKTOP } from '../../../lib/mobile/desktopQuery';

  interface Props {
    grid: { blanks: number; days: GridDay[] };
    occurrences: Occurrence[];
    showEnds: boolean;
    /** dots instead of names, so the whole week fits a phone */
    compact: boolean;
    /** the open day's start, null with none open */
    selected: number | null;
    onpick: (dayStart: number) => void;
  }

  let { grid, occurrences, showEnds, compact, selected, onpick }: Props = $props();

  const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const desktop = new MediaQuery(DESKTOP);

  let pitch = $state(0);

  const weeks = $derived(Math.ceil((grid.blanks + grid.days.length) / 7));
</script>

<div class="cal-grid" class:compact style:--weeks={weeks}>
  <div class="cal-chip-probe" aria-hidden="true" bind:clientHeight={pitch}><div class="cal-chip">probe</div></div>
  {#each WEEKDAYS as weekday (weekday)}
    <div class="cal-dow">{weekday}</div>
  {/each}
  {#each Array.from({ length: grid.blanks }, (_, blank) => blank) as blank (blank)}
    <div class="cal-day other"></div>
  {/each}
  {#each grid.days as day (day.day)}
    <MonthDayCell
      {day}
      chips={dayChips(occurrences, day.start, day.end, showEnds)}
      {pitch}
      {compact}
      fitToHeight={desktop.current}
      selected={selected === day.start}
      {onpick}
    />
  {/each}
</div>
