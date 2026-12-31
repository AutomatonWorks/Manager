<script lang="ts">
  /* A duration typed as text ("2d 12h", "36h", a bare number of days) between buttons that step it 12 hours, with the
     reason it is refused under it once it is no longer being typed. */
  import { MAX_THRESHOLD_HOURS, durationText, steppedDuration } from '../../../lib/calendar/editing/thresholdDuration';
  import { shake } from '../../../lib/motion/feedback';

  interface Props {
    id: string;
    label: string;
    /** what the buttons say they change */
    stepLabel?: string;
    colour?: string;
    text: string;
    placeholder: string;
    /** the hours in effect, which the buttons step from */
    hours: number | null;
    minHours?: number;
    maxHours?: number;
    /** what stepping down to nothing writes */
    zeroText?: string;
    /** why the text is refused, "" when it is not */
    problem: string;
    /** the element that describes the field while nothing is wrong */
    describedBy?: string;
    onchange: (text: string) => void;
  }

  let {
    id, label, stepLabel = label, colour = '', text, placeholder, hours, minHours = 0, maxHours = MAX_THRESHOLD_HOURS, zeroText = durationText(0), problem, describedBy, onchange,
  }: Props = $props();

  let input: HTMLInputElement;
  // half a duration is no mistake yet
  let typing = $state(false);

  const errorId = $derived(`rem-error-${id}`);
  const invalid = $derived(problem !== '');
  const shownProblem = $derived(typing ? '' : problem);

  export function focus(): void {
    typing = false;
    input.focus();
    shake(document.getElementById(errorId));
  }

  function type(typed: string): void {
    typing = true;
    onchange(typed);
  }

  function step(direction: -1 | 1): void {
    if (hours === null) {
      return;
    }
    const next = steppedDuration(hours, direction, maxHours, minHours);
    onchange((next === durationText(0)) ? zeroText : next);
  }
</script>

<div class="rem-th-row">
  <label class="rem-th-name {colour}" for="rem-{id}">{label}</label>
  <span class="num-wrap rem-th-box" class:invalid={shownProblem !== ''}>
    <button
      type="button"
      class="num-btn num-minus"
      title="Decrease {stepLabel} by 12 hours"
      aria-label="Decrease {stepLabel} by 12 hours"
      disabled={invalid || (hours === null) || (hours <= minHours)}
      onclick={() => step(-1)}>&minus;</button
    >
    <input
      type="text"
      id="rem-{id}"
      autocomplete="off"
      spellcheck="false"
      aria-invalid={shownProblem !== ''}
      aria-describedby={(shownProblem === '') ? describedBy : errorId}
      {placeholder}
      value={text}
      bind:this={input}
      oninput={(event) => type(event.currentTarget.value)}
      onblur={() => (typing = false)}
    />
    <button
      type="button"
      class="num-btn num-plus"
      title="Increase {stepLabel} by 12 hours"
      aria-label="Increase {stepLabel} by 12 hours"
      disabled={invalid || (hours === null) || (hours >= maxHours)}
      onclick={() => step(1)}>+</button
    >
  </span>
</div>
{#if shownProblem !== ''}<p class="rem-error rem-th-error" role="alert" id={errorId}>{shownProblem}</p>{/if}
