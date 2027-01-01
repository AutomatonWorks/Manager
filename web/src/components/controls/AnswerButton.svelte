<script lang="ts">
  /* A button that answers on itself: once its work is done, its label blurs into a check and the answer for a moment.
     Both faces share one grid cell, so the button never changes size. */
  import Icon from '../icons/Icon.svelte';
  import type { BuiltinName } from '../../lib/icons/iconsBuiltin';

  interface Props {
    label: string;
    answer: string;
    glyph?: BuiltinName;
    /** drawn after the label */
    endGlyph?: BuiltinName;
    /** what a screen reader says instead of the label, until the answer shows */
    accessibleLabel?: string;
    primary?: boolean;
    disabled?: boolean;
    /** resolves true once it is done */
    onpress: () => Promise<boolean>;
  }

  let { label, answer, glyph, endGlyph, accessibleLabel, primary = false, disabled = false, onpress }: Props = $props();

  const ANSWER_MS = 1600;

  let answered = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function press(): Promise<void> {
    if (!(await onpress())) {
      return;
    }
    answered = true;
    clearTimeout(timer);
    timer = setTimeout(() => (answered = false), ANSWER_MS);
  }
</script>

<button
  type="button"
  class="answer-btn"
  class:primary
  class:answered
  aria-label={answered ? undefined : accessibleLabel}
  {disabled}
  onclick={() => void press()}
>
  <span class="face idle" aria-hidden={answered}>{#if glyph}<Icon {glyph} size="15px" />{/if}{label}{#if endGlyph}<Icon glyph={endGlyph} size="15px" />{/if}</span>
  <span class="face done" aria-hidden={!answered}><Icon glyph="check" size="15px" />{answer}</span>
</button>

<style>
  .answer-btn {
    display: inline-grid;
  }

  .face {
    grid-area: 1 / 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
    transition: opacity 0.2s ease, filter 0.2s ease, transform 0.2s ease;
  }

  .done,
  .answered .idle {
    opacity: 0;
    filter: blur(5px);
    transform: scale(0.8);
  }

  .answered .done {
    opacity: 1;
    filter: none;
    transform: none;
  }
</style>
