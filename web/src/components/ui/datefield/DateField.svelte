<script lang="ts">
  /* Split date/time field from Ultra: D / M / Y, a calendar button, then H : MI.
     Usage: <DateField value={unix} utcOffsetHours={8} onchange={(unix) => ...} />
     `value` is unix seconds, 0 = empty. It is shown as the wall clock of `utcOffsetHours` (a fixed UTC offset,
     e.g. the game's server time); null or absent = the browser's zone. `onchange` gets the new unix seconds
     (seconds zeroed), or 0 while a segment is still empty. `dateActions` / `timeActions` put the caller's own
     buttons (class "datefield-btn") beside the date or the time half. */
  import { untrack, type Snippet } from 'svelte';
  import { clampSegment } from '../../../lib/dates/datefieldGrid';
  import {
    SEGMENT_ORDER, currentParts, dayMonth, daysInMonth, emptyParts, fitDay, partsFromUnix, unixFromParts,
    type DateParts, type SegmentKey,
  } from '../../../lib/dates/datefieldParts';
  import DateCalendarButton from './DateCalendarButton.svelte';
  import DateSegment from './DateSegment.svelte';
  import './datefield.css';

  interface Props {
    value: number;
    utcOffsetHours?: number | null;
    onchange: (value: number) => void;
    disabled?: boolean;
    dateActions?: Snippet;
    timeActions?: Snippet;
  }

  let { value, utcOffsetHours = null, onchange, disabled = false, dateActions, timeActions }: Props = $props();

  const desktop = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

  let row: HTMLDivElement | undefined = $state();
  let parts: DateParts = $state(emptyParts());

  // adopt the caller's value (or offset) whenever it is not what the segments already add up to
  $effect.pre(() => {
    const incoming = value;
    const offset = utcOffsetHours;
    if (untrack(() => unixFromParts($state.snapshot(parts), offset)) !== incoming) {
      parts = partsFromUnix(incoming, offset);
    }
  });

  const today = $derived(currentParts(utcOffsetHours));
  // the month the Day field counts in, which is also where the calendar popup opens
  const month = $derived(dayMonth(parts, today));
  const monthLength = $derived(daysInMonth(month.y, month.m));

  function emit(): void {
    onchange(unixFromParts($state.snapshot(parts), utcOffsetHours));
  }

  function focusNext(key: SegmentKey): void {
    const next = SEGMENT_ORDER[SEGMENT_ORDER.indexOf(key) + 1];
    if (next !== undefined) {
      row?.querySelector<HTMLElement>(`[data-seg="${next}"]`)?.focus();
    }
  }

  function setSegment(key: SegmentKey, n: number, advance: boolean): void {
    parts[key] = clampSegment(key, n, monthLength);
    if ((key === 'm') || (key === 'y')) {
      fitDay(parts, monthLength);
    }
    emit();
    if (advance) {
      focusNext(key);
    }
  }

  function typeSegment(key: SegmentKey, n: number, complete: boolean): void {
    parts[key] = clampSegment(key, n, monthLength);
    // a half-typed year ("202" of 2028) must not knock 29 Feb down to 28
    if ((key === 'm') || ((key === 'y') && complete)) {
      fitDay(parts, monthLength);
    }
    emit();
    if (complete) {
      focusNext(key);
    }
  }

  function settleYear(): void {
    const before = parts.d;
    fitDay(parts, monthLength);
    if (parts.d !== before) {
      emit();
    }
  }

  function pickDate(y: number, m: number, d: number): void {
    parts.y = y;
    parts.m = m;
    parts.d = d;
    emit();
  }
</script>

{#snippet segment(key: SegmentKey)}
  <DateSegment
    segKey={key}
    value={parts[key]}
    {monthLength}
    refYear={month.y}
    refMonth={month.m}
    {desktop}
    {disabled}
    onset={(n, advance) => setSegment(key, n, advance)}
    ontype={(n, complete) => typeSegment(key, n, complete)}
    onsettle={settleYear}
  />
{/snippet}

<div class="datefield-row" bind:this={row}>
  <span class="datefield-half datefield-half-date">
    <span class="datefield-label">D</span>
    {@render segment('d')}
    <span class="datefield-label">M</span>
    {@render segment('m')}
    <span class="datefield-label">Y</span>
    {@render segment('y')}
    <DateCalendarButton y={parts.y} m={parts.m} d={parts.d} today={month} {disabled} onpick={pickDate} />
    {#if dateActions}
      <span class="datefield-slot datefield-slot-date">{@render dateActions()}</span>
    {/if}
  </span>
  <span class="datefield-divider"></span>
  <span class="datefield-half datefield-half-time">
    {@render segment('h')}
    <span class="datefield-sep">:</span>
    {@render segment('mi')}
    {#if timeActions}
      <span class="datefield-slot datefield-slot-time">{@render timeActions()}</span>
    {/if}
  </span>
</div>
