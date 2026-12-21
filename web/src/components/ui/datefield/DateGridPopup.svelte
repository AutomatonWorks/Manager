<script lang="ts">
  /* The grid popup of one segment (desktop): every valid value as a cell, plus the +/-1 arrows to its right. */
  import { SEGMENT_CONFIG, cellLabel } from '../../../lib/dates/datefieldGrid';
  import type { SegmentKey } from '../../../lib/dates/datefieldParts';
  import DateArrows from './DateArrows.svelte';
  import DateMonthLead from './DateMonthLead.svelte';
  import DatePopup from './DatePopup.svelte';

  interface Props {
    anchor: HTMLElement;
    segKey: SegmentKey;
    values: number[];
    active: number | null;
    /** the month the Day grid is shaped like; absent for every other segment */
    lead?: { y: number; m: number };
    onpick: (value: number) => void;
    onstep: (delta: number) => void;
    onclose: () => void;
  }

  let { anchor, segKey, values, active, lead, onpick, onstep, onclose }: Props = $props();
</script>

<DatePopup {anchor} cls="datefield-grid-popup" {onclose}>
  <div class="datefield-grid datefield-grid-{segKey}" style:--datefield-cols={SEGMENT_CONFIG[segKey].cols}>
    {#if lead}
      <DateMonthLead year={lead.y} month={lead.m} />
    {/if}
    {#each values as value (value)}
      <button type="button" class="datefield-cell" class:active={value === active} onclick={() => onpick(value)}>
        {cellLabel(segKey, value)}
      </button>
    {/each}
  </div>
  <DateArrows {onstep} />
</DatePopup>
