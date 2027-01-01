<script lang="ts">
  /* One day of the month grid. On a desktop the cell has a share of the grid's height, so it shows only the chips
     that fit (measured: its chip area's height over one chip's pitch) and a "+N more" line for the rest; on a
     narrow screen the cell grows to fit them all, or shows dots when compact. Clicking or Enter / Space anywhere on it opens the day. */
  import MonthChip from './MonthChip.svelte';
  import MonthDots from './MonthDots.svelte';
  import { chipsThatFit } from '../../../lib/calendar/day/calendarDayFit';
  import { dayTitle } from '../../../lib/calendar/day/calendarDayPanel';
  import type { DayChip, GridDay } from '../../../lib/calendar/month/calendarMonth';

  interface Props {
    day: GridDay;
    chips: DayChip[];
    /** one chip's height plus its gap, from the grid's probe */
    pitch: number;
    compact: boolean;
    fitToHeight: boolean;
    selected: boolean;
    onpick: (dayStart: number) => void;
  }

  let { day, chips, pitch, compact, fitToHeight, selected, onpick }: Props = $props();

  let areaHeight = $state(0);

  const fit = $derived(fitToHeight ? chipsThatFit(areaHeight, pitch, chips.length) : { shown: chips.length, more: 0 });
  const label = $derived(`${dayTitle(day.start)}, ${chips.length} ${(chips.length === 1) ? 'item' : 'items'}`);

  function onkeydown(event: KeyboardEvent): void {
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      onpick(day.start);
    }
  }
</script>

<div
  class="cal-day"
  class:today={day.today}
  class:selected
  role="button"
  tabindex="0"
  aria-label={label}
  aria-pressed={selected}
  data-testid="cal-day"
  data-day={day.day}
  onclick={() => onpick(day.start)}
  {onkeydown}
>
  <div class="dnum">{day.day}</div>
  {#if compact}
    <MonthDots {chips} />
  {:else}
    <div class="cal-day-chips" bind:clientHeight={areaHeight}>
      {#each chips.slice(0, fit.shown) as chip (chip.occurrence.identity)}
        <MonthChip {chip} />
      {/each}
      {#if fit.more > 0}
        <div class="cal-more">+{fit.more} more</div>
      {/if}
    </div>
  {/if}
</div>
