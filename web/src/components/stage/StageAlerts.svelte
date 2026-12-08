<script lang="ts">
  /* Why the run cannot start, or only starts "Anyway": kept at the bottom of the stage pane, right above the
     button it explains. Empty strings are skipped. */
  interface Props {
    messages: string[];
  }

  let { messages }: Props = $props();

  const shown = $derived(messages.filter((text) => text !== ''));
</script>

{#if shown.length > 0}
  <div class="stage-alerts" role="alert">
    {#each shown as text, index (index)}
      <p class="stage-alert">{text}</p>
    {/each}
  </div>
{/if}
