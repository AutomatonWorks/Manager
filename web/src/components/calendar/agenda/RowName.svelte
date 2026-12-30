<script lang="ts">
  /* The left of every calendar row: its icon (a notice falls back to the warning triangle), the name, the x2/x3
     drop bonus, and the tags: hidden (by a filter rule, listed on request), recurring (Upcoming only, #10), and "edited" with which source fields the
     item no longer follows. Rendered straight into the row's .txt. */
  import Icon from '../../icons/Icon.svelte';
  import { editedTip } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';

  interface Props {
    row: CalendarRow;
    showRecurring?: boolean;
  }

  let { row, showRecurring = false }: Props = $props();

  const NOTICE_ICON = 'streamline-color:warning-triangle-flat';
  const icon = $derived(row.icon || ((row.category === 'notice') ? NOTICE_ICON : ''));
</script>

{#if icon}
  <Icon value={icon} size="15px" class="lbl-icon" />
{/if}
<span class="lbl">{row.name}</span>
{#if row.multiplier > 0}
  <span class="mult-badge">x{row.multiplier}</span>
{/if}
{#if showRecurring && row.recurring}
  <span class="cal-recurring" title="Recurring" aria-label="Recurring"><Icon glyph="repeat" size="13px" /></span>
{/if}
{#if row.hidden}
  <span class="cal-tag cal-hidden" title="A filter rule hides it">hidden</span>
{/if}
{#if row.editedFields.length > 0}
  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <span class="cal-tag cal-edited" role="note" data-tip={editedTip(row)} tabindex="0">edited</span>
{/if}
