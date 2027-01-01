<script lang="ts">
  /* The row under the month view's head: one button per chip kind plus All types, then what the grid shows. Names is
     for phones, whose grid draws dots without it. */
  import { KINDS, type ChipKind, type MonthFilter } from '../../../lib/calendar/month/calendarMonth';

  interface Props {
    filter: MonthFilter;
    showEnds: boolean;
    showNames: boolean;
    phone: boolean;
  }

  let { filter = $bindable(), showEnds = $bindable(), showNames = $bindable(), phone }: Props = $props();

  function pickKind(kind: ChipKind | ''): void {
    filter = { ...filter, kind };
  }
</script>

<div class="cal-types">
  <div class="cal-filter" role="group" aria-label="Filter by type">
    <button type="button" class="cal-filter-btn" aria-pressed={filter.kind === ''} onclick={() => pickKind('')}>All types</button>
    {#each KINDS as [kind, label] (kind)}
      <button type="button" class="cal-filter-btn k-{kind}" aria-pressed={filter.kind === kind} onclick={() => pickKind(kind)}>{label}</button>
    {/each}
  </div>
  <div class="cal-shows">
    <label><input type="checkbox" bind:checked={showEnds} /> End dates</label>
    <label><input type="checkbox" bind:checked={filter.projected} /> Projected</label>
    {#if phone}
      <label><input type="checkbox" bind:checked={showNames} /> Names</label>
    {/if}
  </div>
</div>
