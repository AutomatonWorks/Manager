<script lang="ts">
  /* Ultra's seelie-style one-line snooze picker: the stops are every server reset from the next one up to the
     row's snoozeMax, plus snoozeMax itself; < > step a day, << >> jump to either end. Escape (through the dialog
     stack, above any modal), a press outside, a scroll that moves its button or a resize close it. It grows out of
     its button and shrinks back into it. */
  import { onMount } from 'svelte';
  import Icon from '../../icons/Icon.svelte';
  import { offsetHours, snooze } from '../../../lib/calendar/calendar.svelte';
  import { snoozeLabel, snoozeStops } from '../../../lib/calendar/reminders/calendarSnooze';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { registerDialog } from '../../../lib/dialogs/modalStack';
  import { closeSnoozePicker } from '../../../lib/calendar/reminders/snoozePicker.svelte';
  import { PHONE } from '../../../lib/mobile/phoneNav.svelte';
  import { pop as popTransition } from '../../../lib/motion/transitions';

  interface Props {
    row: CalendarRow;
    anchor: HTMLElement;
  }

  let { row, anchor }: Props = $props();

  // the picker's own layer: above the modals (30) and below the confirm dialog (60)
  const LAYER = 50;
  const GAP = 4;
  const EDGE = 8;
  const MOVED_PX = 1;

  const stops = $derived(snoozeStops(row.snoozeMax, offsetHours(row.game), Date.now() / 1000));
  let index = $state(0);
  let pop: HTMLDivElement;
  let goButton: HTMLButtonElement;
  let top = $state(0);
  let left = $state(0);
  let origin = $state('');
  let placedAt: DOMRect;

  /** Beside the button on a wide screen, centred on it; under it (or over it, short of room) on a phone, or when
      the right side has no room. */
  function place(): void {
    const at = anchor.getBoundingClientRect();
    placedAt = at;
    // the laid-out size: the box on screen is still growing
    const size = { width: pop.offsetWidth, height: pop.offsetHeight };
    const besideLeft = at.right + GAP;
    if (!window.matchMedia(PHONE).matches && ((besideLeft + size.width) <= (window.innerWidth - EDGE))) {
      left = besideLeft;
      top = Math.max(EDGE, Math.min(at.top + ((at.height - size.height) / 2), window.innerHeight - size.height - EDGE));
      growFrom(at);
      return;
    }
    const below = (window.innerHeight - at.bottom) >= (size.height + EDGE);
    top = Math.max(EDGE, below ? (at.bottom + GAP) : (at.top - size.height - GAP));
    left = Math.max(EDGE, Math.min(at.left, window.innerWidth - size.width - EDGE));
    growFrom(at);
  }

  function growFrom(at: DOMRect): void {
    origin = `${at.left + (at.width / 2) - left}px ${at.top + (at.height / 2) - top}px`;
  }

  function onOutside(event: PointerEvent): void {
    const target = event.target as Node;
    if (!pop.contains(target) && !anchor.contains(target)) {
      closeSnoozePicker();
    }
  }

  /** Scroll events also come from other boxes, from the browser holding the view still while content loads above, and
      late from before the press: the picker still fits its button after those. */
  function onScroll(): void {
    const at = anchor.getBoundingClientRect();
    if ((Math.abs(at.top - placedAt.top) >= MOVED_PX) || (Math.abs(at.left - placedAt.left) >= MOVED_PX)) {
      closeSnoozePicker();
    }
  }

  onMount(() => {
    place();
    goButton.focus({ preventScroll: true });
    const unregister = registerDialog(LAYER, closeSnoozePicker);
    document.addEventListener('pointerdown', onOutside, true);
    window.addEventListener('scroll', onScroll, true);
    window.addEventListener('resize', closeSnoozePicker);
    return () => {
      unregister();
      document.removeEventListener('pointerdown', onOutside, true);
      window.removeEventListener('scroll', onScroll, true);
      window.removeEventListener('resize', closeSnoozePicker);
    };
  });

  function step(to: number): void {
    index = Math.max(0, Math.min(stops.length - 1, to));
  }

  function pick(): void {
    // read before closing: closing clears the store the props come from
    const target = row;
    const until = stops[index];
    closeSnoozePicker();
    void snooze(target, until);
  }
</script>

<div class="snooze-pop" bind:this={pop} style:top="{top}px" style:left="{left}px" style:z-index={LAYER} style:transform-origin={origin} transition:popTransition|global data-testid="snooze-picker">
  <button type="button" class="snooze-go" bind:this={goButton} onclick={pick}><Icon glyph="snooze" size="15px" /><span>Snooze</span></button>
  <button type="button" class="snooze-nav" title="Soonest" disabled={index === 0} onclick={() => step(0)}>&lt;&lt;</button>
  <button type="button" class="snooze-nav" title="One day less" disabled={index === 0} onclick={() => step(index - 1)}>&lt;</button>
  <span class="snooze-at">{snoozeLabel(stops[index], clock.now)}</span>
  <button type="button" class="snooze-nav" title="One day more" disabled={index === stops.length - 1} onclick={() => step(index + 1)}>&gt;</button>
  <button type="button" class="snooze-nav" title="Until it ends" disabled={index === stops.length - 1} onclick={() => step(stops.length - 1)}>&gt;&gt;</button>
</div>
