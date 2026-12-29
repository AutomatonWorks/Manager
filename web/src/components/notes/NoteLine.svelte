<script lang="ts">
  /* One note line (Ultra's noteLine): a severity dot, the bold label, the coloured value and, when the text reads
     as a real N/M pair, a meter bar. The colon after the label is CSS, not text.
     A value that changes rolls its digits, unless the line now says something else. */
  import RollingText from '../ui/motion/RollingText.svelte';
  import { parseLine } from '../../lib/notes/notesLines';

  let { text, level }: { text: string; level: string } = $props();

  const line = $derived(parseLine(text, level));
</script>

<div class="line {line.level}" data-testid="note-line">
  <div class="txt">
    {#if line.label !== null}
      <span class="lbl colon">{line.label}</span> <span class="val">{#key line.label}<RollingText text={line.value} />{/key}</span>
    {:else}
      <span class="val">{#key line.label}<RollingText text={line.value} />{/key}</span>
    {/if}
  </div>
  {#if line.meterPercent !== null}
    <div class="meter"><i style:width="{line.meterPercent}%"></i></div>
  {/if}
</div>
