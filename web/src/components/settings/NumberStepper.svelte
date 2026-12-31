<script lang="ts">
  /* Ultra's themed number stepper (ui/numstepper.js): - / + around the input, hold to repeat. min and max
     are only hints for the steps: a typed value goes out as typed, and the automaton says if it refuses it. */
  import { numberValue } from '../../lib/settings/settingsSchema';

  interface Props {
    id: string;
    value: unknown;
    min: number | null;
    max: number | null;
    /** the - / + step; 1 unless given */
    step?: number;
    /** shown after the number, inside the box ("h", "%") */
    unit?: string;
    /** the input's accessible name, when no <label> wraps the stepper */
    label?: string;
    placeholder?: string;
    disabled: boolean;
    onchange: (value: number | string) => void;
  }

  let { id, value, min, max, step: stepSize = 1, unit = '', label, placeholder, disabled, onchange }: Props = $props();

  // wait HOLD_DELAY after the first step, then repeat, speeding up to the REPEAT_MIN floor
  const HOLD_DELAY = 350;
  const REPEAT_START = 180;
  const REPEAT_MIN = 40;
  const REPEAT_ACCEL = 0.86;

  let input: HTMLInputElement;
  let timer: ReturnType<typeof setTimeout> | undefined;

  function step(direction: number): void {
    if (direction > 0) {
      input.stepUp();
    } else {
      input.stepDown();
    }
    onchange(numberValue(input.value));
  }

  function startHold(event: PointerEvent, direction: number): void {
    event.preventDefault();
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    step(direction);
    let interval = REPEAT_START;
    const tick = (): void => {
      step(direction);
      interval = Math.max(REPEAT_MIN, interval * REPEAT_ACCEL);
      timer = setTimeout(tick, interval);
    };
    timer = setTimeout(tick, HOLD_DELAY);
  }

  function stopHold(): void {
    clearTimeout(timer);
  }
</script>

<span class="num-wrap">
  <button type="button" class="num-btn num-minus" tabindex="-1" aria-hidden="true" {disabled}
    onpointerdown={(event) => startHold(event, -1)} onpointerup={stopHold} onpointercancel={stopHold}>&minus;</button>
  <span class="num-value">
    <input
      {id}
      aria-label={label}
      {placeholder}
      bind:this={input}
      type="number"
      step={stepSize}
      min={min ?? undefined}
      max={max ?? undefined}
      value={String(value ?? '')}
      {disabled}
      oninput={(event) => onchange(numberValue(event.currentTarget.value))}
    />
    {#if unit}<span class="num-unit">{unit}</span>{/if}
  </span>
  <button type="button" class="num-btn num-plus" tabindex="-1" aria-hidden="true" {disabled}
    onpointerdown={(event) => startHold(event, 1)} onpointerup={stopHold} onpointercancel={stopHold}>+</button>
</span>

<style>
  .num-wrap input {
    width: 56px;
  }

  /* number and unit centred together: the input only as wide as what is typed in it, the box a fixed width so
     steppers in a column line up; a parent sets --num-value-width when its units need more room */
  .num-value:has(.num-unit) {
    min-width: var(--num-value-width, 62px);
  }

  .num-value:has(.num-unit) input {
    width: 4ch;
    field-sizing: content;
    min-width: 1ch;
    padding-right: 0;
  }
</style>
