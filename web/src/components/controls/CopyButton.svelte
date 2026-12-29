<script lang="ts">
  /* A button that copies: once it has, its icon and label blur into a check and "Copied" for a moment. Both faces
     share one grid cell, so the button never changes size. */
  import Icon from '../icons/Icon.svelte';

  interface Props {
    label: string;
    /** resolves true once the text is on the clipboard */
    oncopy: () => Promise<boolean>;
  }

  let { label, oncopy }: Props = $props();

  const COPIED_MS = 1600;

  let copied = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function copy(): Promise<void> {
    if (!(await oncopy())) {
      return;
    }
    copied = true;
    clearTimeout(timer);
    timer = setTimeout(() => (copied = false), COPIED_MS);
  }
</script>

<button class="primary copy-btn" class:copied onclick={() => void copy()}>
  <span class="face idle" aria-hidden={copied}><Icon glyph="copy" size="15px" />{label}</span>
  <span class="face done" aria-hidden={!copied}><Icon glyph="check" size="15px" />Copied</span>
</button>

<style>
  .copy-btn {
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
  .copied .idle {
    opacity: 0;
    filter: blur(5px);
    transform: scale(0.8);
  }

  .copied .done {
    opacity: 1;
    filter: none;
    transform: none;
  }
</style>
