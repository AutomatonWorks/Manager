/* Which row's snooze picker is open, and the button it hangs off. One picker for the whole page, drawn outside
   every modal (components/calendar/SnoozePicker.svelte) so a modal's own transform never shifts it. */

import type { CalendarRow } from '../calendarTypes';

export const snoozePicker = $state<{ row: CalendarRow | null; anchor: HTMLElement | null }>({ row: null, anchor: null });

/** A second press on the same button closes it. */
export function toggleSnoozePicker(row: CalendarRow, anchor: HTMLElement): void {
  const same = snoozePicker.anchor === anchor;
  snoozePicker.row = same ? null : row;
  snoozePicker.anchor = same ? null : anchor;
}

export function closeSnoozePicker(): void {
  snoozePicker.row = null;
  snoozePicker.anchor = null;
}
