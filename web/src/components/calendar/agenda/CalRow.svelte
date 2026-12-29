<script lang="ts">
  /* One row of a game's compact card (Ultra's calRow): severity dot, done and snooze, the name, the countdown with
     the exact window in its bubble, and the edit pencil. A preview row (the next cycle of a done recurring item)
     keeps the buttons' footprint but hides them: it cannot be completed or snoozed itself. */
  import LeadButtons from './LeadButtons.svelte';
  import RowActions from './RowActions.svelte';
  import RowName from './RowName.svelte';
  import { calStatus, timerClass, windowTip } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { isLeaving } from '../../../lib/calendar/calendar.svelte';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { leaveRow } from '../../../lib/motion/transitions';

  interface Props {
    row: CalendarRow;
    onedit: (row: CalendarRow) => void;
  }

  let { row, onedit }: Props = $props();

  const status = $derived(calStatus(row, clock.now));
</script>

<div class="line {status.level} cal-row" class:notice={row.category === 'notice'} class:is-hidden={row.hidden} data-testid="cal-row" data-key={row.key} out:leaveRow|global={{ active: () => isLeaving(row) }}>
  <div class="cal-lead" class:void={row.preview}><LeadButtons {row} /></div>
  <div class="txt">
    <RowName {row} />
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <span class="val {timerClass(status.kind)}" role="note" data-tip={windowTip(row)} tabindex="0">{status.text}</span>
  </div>
  <RowActions {row} {onedit} />
</div>
