<script lang="ts">
  /* The small vertical +/-1 pair of every grid popup. Up goes back one and down forward, like the keyboard. */
  interface Props {
    onstep: (delta: number) => void;
  }

  let { onstep }: Props = $props();
</script>

<span class="datefield-arrows">
  <button type="button" class="datefield-arrow" tabindex="-1" aria-label="Previous" onclick={() => onstep(-1)}>
    <svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M1 7.5 5 2.5 9 7.5Z" fill="currentColor" /></svg>
  </button>
  <button type="button" class="datefield-arrow" tabindex="-1" aria-label="Next" onclick={() => onstep(1)}>
    <svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M1 2.5 5 7.5 9 2.5Z" fill="currentColor" /></svg>
  </button>
</span>
