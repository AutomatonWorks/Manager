<script lang="ts">
  /* A day's items on the phone's compact month: one dot per item coloured by kind, hollow when only its end falls on
     the day and faded when projected, then "+N" for the rest. */
  import type { DayChip } from '../../../lib/calendar/month/calendarMonth';

  interface Props {
    chips: DayChip[];
  }

  let { chips }: Props = $props();

  const MAX_DOTS = 3;
  const hidden = $derived(chips.length - MAX_DOTS);
</script>

<div class="cal-dots">
  {#each chips.slice(0, MAX_DOTS) as chip (chip.occurrence.identity)}
    <span class="cal-dot k-{chip.occurrence.kind}" class:end={chip.endOnly} class:proj={chip.occurrence.projected}></span>
  {/each}
</div>
{#if hidden > 0}
  <div class="cal-dots-more">+{hidden}</div>
{/if}
