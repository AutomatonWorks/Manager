<script lang="ts">
  /* Ultra's seelie-style one-line snooze picker: the stops are every server reset from the next one up to the
     row's snoozeMax, plus snoozeMax itself; single chevrons step one stop, double ones jump to either end, and a
     lone stop has none. Escape (through the dialog stack, above any modal), a press outside, a scroll that moves its
     button or a resize close it. It grows out of its button and shrinks back into it. */
  import { onMount } from 'svelte';
  import Icon from '../../icons/Icon.svelte';
  import { offsetHours, snooze } from '../../../lib/calendar/calendar.svelte';
  import { snoozeRemaining, snoozeStops, snoozeTarget } from '../../../lib/calendar/reminders/calendarSnooze';
  import type { BuiltinName } from '../../../lib/icons/iconsBuiltin';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { errorBarHeight } from '../../../lib/dialogs/errorBar';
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
  const hasChoice = $derived(stops.length > 1);
  let index = $state(0);
  const shown = $derived(snoozeTarget(stops[index]));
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
    const highest = errorBarHeight() + EDGE;
    // the laid-out size: the box on screen is still growing
    const size = { width: pop.offsetWidth, height: pop.offsetHeight };
    const besideLeft = at.right + GAP;
    if (!window.matchMedia(PHONE).matches && ((besideLeft + size.width) <= (window.innerWidth - EDGE))) {
      left = besideLeft;
      top = Math.max(highest, Math.min(at.top + ((at.height - size.height) / 2), window.innerHeight - size.height - EDGE));
      growFrom(at);
      return;
    }
    const below = (window.innerHeight - at.bottom) >= (size.height + EDGE);
    top = Math.max(highest, below ? (at.bottom + GAP) : (at.top - size.height - GAP));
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

{#snippet nav(glyph: BuiltinName, label: string, to: number, disabled: boolean)}
  <button type="button" class="snooze-nav" title={label} aria-label={label} {disabled} onclick={() => step(to)}><Icon {glyph} size="16px" /></button>
{/snippet}

<div class="snooze-pop" class:has-nav={hasChoice} bind:this={pop} style:top="{top}px" style:left="{left}px" style:z-index={LAYER} style:transform-origin={origin} transition:popTransition|global data-testid="snooze-picker">
  <button type="button" class="snooze-go" bind:this={goButton} onclick={pick}><Icon glyph="snooze" size="15px" /><span>Snooze</span></button>
  {#if hasChoice}
    {@render nav('chevronsLeft', 'Earliest time', 0, index === 0)}
    {@render nav('chevronLeft', 'Earlier', index - 1, index === 0)}
  {/if}
  <div class="snooze-at">
    <span class="snooze-date">{shown.day} &middot; {shown.time}</span>
    <span class="snooze-in">{snoozeRemaining(stops[index], clock.now)}</span>
  </div>
  {#if hasChoice}
    {@render nav('chevron', 'Later', index + 1, index === (stops.length - 1))}
    {@render nav('chevronsRight', 'Latest time', stops.length - 1, index === (stops.length - 1))}
  {/if}
</div>
