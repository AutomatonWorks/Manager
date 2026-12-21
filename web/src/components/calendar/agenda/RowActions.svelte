<script lang="ts">
  /* The right end of a calendar row: revert to the source's original (only on an edited source item the server
     calls revertable, #8) and the pencil that opens the item modal. */
  import Icon from '../../icons/Icon.svelte';
  import { revert } from '../../../lib/calendar/calendar.svelte';
  import { editTarget } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';

  interface Props {
    row: CalendarRow;
    onedit: (row: CalendarRow) => void;
  }

  let { row, onedit }: Props = $props();

  const editTitle = $derived(row.category === 'notice' ? 'Edit notice' : 'Edit item');
</script>

{#if row.revertable && !row.preview}
  <button class="icon cal-revert" title="Revert to the original" aria-label="Revert to the original" onclick={() => void revert(row)}
    ><Icon glyph="undo" size="14px" /></button
  >
{/if}
<button class="icon cal-edit" title={editTitle} aria-label={editTitle} onclick={() => onedit(editTarget(row))}
  ><Icon glyph="pencil" size="14px" /></button
>
