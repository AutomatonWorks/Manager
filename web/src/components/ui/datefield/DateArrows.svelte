<script lang="ts">
  /* The small vertical +/-1 pair of every grid popup. Up goes back one and down forward, like the keyboard. */
  import ArrowButton from '../../controls/ArrowButton.svelte';

  interface Props {
    onstep: (delta: number) => void;
  }

  let { onstep }: Props = $props();
</script>

<span class="datefield-arrows">
  <ArrowButton direction="up" tabindex={-1} aria-label="Previous" onclick={() => onstep(-1)} />
  <ArrowButton direction="down" tabindex={-1} aria-label="Next" onclick={() => onstep(1)} />
</span>
