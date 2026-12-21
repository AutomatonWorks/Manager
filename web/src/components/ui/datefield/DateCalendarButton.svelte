<script lang="ts">
  /* The calendar-month button: a popup that sets Day, Month and Year together. While it is open the arrow keys
     walk the date a day at a time, across month ends. */
  import { ARROW_STEPS, MONTH_NAMES } from '../../../lib/dates/datefieldGrid';
  import { daysInMonth, shiftMonth, stepDate } from '../../../lib/dates/datefieldParts';
  import DateMonthLead from './DateMonthLead.svelte';
  import DatePopup from './DatePopup.svelte';

  interface Props {
    /** the set date; null parts fall back to `today` */
    y: number | null;
    m: number | null;
    d: number | null;
    today: { y: number; m: number };
    disabled: boolean;
    onpick: (y: number, m: number, d: number) => void;
  }

  let { y, m, d, today, disabled, onpick }: Props = $props();

  let button: HTMLButtonElement | undefined = $state();
  let open = $state(false);
  let view = $state({ y: 1, m: 1 });

  const dayCount = $derived(daysInMonth(view.y, view.m));
  const days = $derived(Array.from({ length: dayCount }, (_, index) => index + 1));

  function openPopup(): void {
    if (disabled) {
      return;
    }
    view = { y: y ?? today.y, m: m ?? today.m };
    open = true;
  }

  function onKeyDown(event: KeyboardEvent): void {
    const step = ARROW_STEPS[event.key];
    if ((step === undefined) || !open) {
      return;
    }
    event.preventDefault();
    const next = stepDate({ y: y ?? view.y, m: m ?? view.m, d: d ?? 1 }, step);
    onpick(next.y, next.m, next.d);
    view = { y: next.y, m: next.m };
  }

  function pickDay(day: number): void {
    onpick(view.y, view.m, day);
    open = false;
  }
</script>

<button
  bind:this={button}
  type="button"
  class="datefield-cal-btn"
  title="Pick a date"
  aria-label="Pick a date"
  {disabled}
  onclick={openPopup}
  onkeydown={onKeyDown}
>
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" />
  </svg>
</button>

{#if open && (button !== undefined)}
  <DatePopup anchor={button} cls="datefield-cal-popup" onclose={() => { open = false; }}>
    <div class="datefield-cal-head">
      <button type="button" class="datefield-arrow" tabindex="-1" aria-label="Previous month" onclick={() => { view = shiftMonth(view, -1); }}>
        <svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M7 1 2.5 5 7 9" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>
      </button>
      <span>{MONTH_NAMES[view.m - 1]} {view.y}</span>
      <button type="button" class="datefield-arrow" tabindex="-1" aria-label="Next month" onclick={() => { view = shiftMonth(view, 1); }}>
        <svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M3 1 7.5 5 3 9" fill="none" stroke="currentColor" stroke-width="1.6" /></svg>
      </button>
    </div>
    <div class="datefield-cal-grid">
      <DateMonthLead year={view.y} month={view.m} />
      {#each days as day (day)}
        <button
          type="button"
          class="datefield-cell"
          class:active={(y === view.y) && (m === view.m) && (d === day)}
          onclick={() => pickDay(day)}
        >
          {day}
        </button>
      {/each}
    </div>
  </DatePopup>
{/if}
