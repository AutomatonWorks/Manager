<script lang="ts">
  /* One date/time segment. Desktop: a typeable text input whose focus opens a grid popup. Touch: a native
     <select>, so the platform's own picker takes over and no popup code runs. */
  import {
    ARROW_STEPS, SEGMENT_CONFIG, SEGMENT_NAMES, formatSegment, gridValues, sanitizeTyped, selectValues,
  } from '../../../lib/dates/datefieldGrid';
  import type { SegmentKey } from '../../../lib/dates/datefieldParts';
  import DateGridPopup from './DateGridPopup.svelte';

  interface Props {
    segKey: SegmentKey;
    value: number | null;
    /** length of the month the Day field counts in */
    monthLength: number;
    /** the year and month the Day field counts in (today's until set): shapes the Day grid, centres the Year grid */
    refYear: number;
    refMonth: number;
    desktop: boolean;
    disabled: boolean;
    /** the element saying why the field was refused */
    errorId: string | undefined;
    /** a picked or stepped value; `advance` moves focus on to the next segment */
    onset: (value: number, advance: boolean) => void;
    /** a typed value (not repadded under the cursor); `complete` once the field is full */
    ontype: (value: number, complete: boolean) => void;
    /** the field lost focus: the Year may now leave the day past its month's end */
    onsettle: () => void;
  }

  let { segKey, value, monthLength, refYear, refMonth, desktop, disabled, errorId, onset, ontype, onsettle }: Props = $props();

  const config = $derived(SEGMENT_CONFIG[segKey]);
  const text = (n: number | null): string => ((n === null) ? '' : formatSegment(segKey, n));

  // bind:this leaves null behind on unmount
  let input: HTMLInputElement | null | undefined = $state();
  let open = $state(false);
  // while a keystroke is being typed the field shows what was typed, not the clamped, repadded value
  let typing = false;

  $effect(() => {
    const shown = text(value);
    if (input && !typing) {
      input.value = shown;
    }
  });

  function showSettled(): void {
    typing = false;
    if (input) {
      input.value = text(value);
    }
  }

  function onInput(): void {
    if (!input) {
      return;
    }
    const digits = sanitizeTyped(input.value, config.digits);
    input.value = digits;
    if (digits === '') {
      return;
    }
    typing = true;
    ontype(parseInt(digits, 10), digits.length >= config.digits);
  }

  function onBlur(): void {
    // a tick later, so document.activeElement is where focus actually went
    setTimeout(() => {
      if (!input) {
        return;
      }
      showSettled();
      if (segKey === 'y') {
        onsettle();
      }
      if (open && (document.activeElement !== input)) {
        open = false;
      }
    }, 0);
  }

  function onKeyDown(event: KeyboardEvent): void {
    const step = ARROW_STEPS[event.key];
    if ((step === undefined) || (value === null)) {
      return;
    }
    event.preventDefault();
    showSettled();
    onset(value + step, false);
  }

  function pick(picked: number): void {
    showSettled();
    onset(picked, true);
    open = false;
  }

  function step(delta: number): void {
    showSettled();
    onset((value ?? config.min) + delta, false);
  }

  const cells = $derived(gridValues(segKey, monthLength, value ?? refYear));
  const options = $derived(selectValues(segKey, monthLength, new Date().getFullYear(), value));

  function onSelect(event: Event): void {
    const chosen = (event.currentTarget as HTMLSelectElement).value;
    if (chosen !== '') {
      onset(parseInt(chosen, 10), true);
    }
  }
</script>

{#if desktop}
  <input
    bind:this={input}
    type="text"
    inputmode="numeric"
    autocomplete="off"
    class={(segKey === 'y') ? 'datefield-year' : 'datefield-seg'}
    data-seg={segKey}
    aria-label={SEGMENT_NAMES[segKey]}
    aria-invalid={errorId !== undefined}
    aria-describedby={errorId}
    {disabled}
    oninput={onInput}
    onblur={onBlur}
    onfocus={() => { open = !input?.hasAttribute('data-quiet-focus'); }}
    onclick={() => { open = true; }}
    onkeydown={onKeyDown}
  />
  {#if open && input && !disabled}
    <DateGridPopup
      anchor={input}
      {segKey}
      values={cells}
      active={value}
      lead={(segKey === 'd') ? { y: refYear, m: refMonth } : undefined}
      onpick={pick}
      onstep={step}
      onclose={() => { open = false; }}
    />
  {/if}
{:else}
  <select
    class={(segKey === 'y') ? 'datefield-sel datefield-sel-year' : 'datefield-sel'}
    data-seg={segKey}
    aria-label={SEGMENT_NAMES[segKey]}
    aria-invalid={errorId !== undefined}
    aria-describedby={errorId}
    {disabled}
    onchange={onSelect}
  >
    <option value="" selected={value === null}></option>
    {#each options as option (option)}
      <option value={String(option)} selected={option === value}>{formatSegment(segKey, option)}</option>
    {/each}
  </select>
{/if}
