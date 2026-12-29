<script lang="ts">
  /* The row the Completed and Upcoming modals share (Ultra's _modalRow): the lead buttons, the name with its tags
     on top, a small status line under it in the server's level colour (with the "snoozed for" countdown on a
     snoozed row), and the right-hand actions. Each modal brings its own status text. */
  import type { Snippet } from 'svelte';
  import Icon from '../../icons/Icon.svelte';
  import RowActions from './RowActions.svelte';
  import RowName from './RowName.svelte';
  import { calDelta, windowTip } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow, Level } from '../../../lib/calendar/calendarTypes';
  import { isLeaving } from '../../../lib/calendar/calendar.svelte';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { leaveRow } from '../../../lib/motion/transitions';

  interface Props {
    row: CalendarRow;
    text: string;
    level: Level;
    statusClass?: string;
    showRecurring?: boolean;
    lead: Snippet;
    onedit: (row: CalendarRow) => void;
  }

  let { row, text, level, statusClass = '', showRecurring = false, lead, onedit }: Props = $props();
</script>

<div class="line {level} compl-row" class:is-hidden={row.hidden} data-testid="cal-modal-row" data-key={row.key} out:leaveRow|global={{ active: () => isLeaving(row) }}>
  <div class="cal-lead">{@render lead()}</div>
  <div class="compl-left">
    <div class="txt"><RowName {row} {showRecurring} showSnoozed /></div>
    <div class="compl-status">
      <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
      <div class="val compl-date {statusClass}" role="note" data-tip={windowTip(row)} tabindex="0">{text}</div>
      {#if row.snoozed && (row.snoozedUntil !== null)}
        <span class="snooze-pill"><Icon glyph="snooze" size="11px" />snoozed for {calDelta(row.snoozedUntil - clock.now)}</span>
      {/if}
    </div>
  </div>
  <RowActions {row} {onedit} />
</div>
