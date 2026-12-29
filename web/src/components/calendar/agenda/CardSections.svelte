<script lang="ts">
  /* What one account's part of a game card lists: what is active or starting soon, by category. Notices come first
     without a header of their own, framed together as a quiet FYI strip. With nothing active it says so and points
     at the month view. */
  import CalRow from './CalRow.svelte';
  import { compactSections } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { anyLeaving } from '../../../lib/calendar/calendar.svelte';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { leaveRow } from '../../../lib/motion/transitions';

  interface Props {
    rows: CalendarRow[];
    onmonth: () => void;
    onedit: (row: CalendarRow) => void;
  }

  let { rows, onmonth, onedit }: Props = $props();

  const sections = $derived(compactSections(rows, clock.now));
</script>

{#each sections as section (section.category)}
  {#if section.category === 'notice'}
    <div class="notice-group">
      {#each section.rows as row (row.key)}
        <CalRow {row} {onedit} />
      {/each}
    </div>
  {:else}
    <div class="cal-section" out:leaveRow={{ active: anyLeaving }}>{section.title}</div>
    {#each section.rows as row (row.key)}
      <CalRow {row} {onedit} />
    {/each}
  {/if}
{:else}
  <div class="cal-empty">
    Nothing active right now. Check the <button type="button" class="link-btn" onclick={onmonth}>calendar</button>.
  </div>
{/each}
