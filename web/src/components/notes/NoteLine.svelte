<script lang="ts">
  /* One note line (Ultra's noteLine): a severity dot, the bold label, a dotted leader, the coloured value and,
     when the text reads as a real N/M pair, a meter bar. A text without a label has no leader.
     A value that changes rolls its digits, unless the line now says something else. */
  import RollingText from '../ui/motion/RollingText.svelte';
  import { parseLine } from '../../lib/notes/notesLines';

  let { text, level }: { text: string; level: string } = $props();

  const line = $derived(parseLine(text, level));
</script>

<div class="line {line.level}" data-testid="note-line">
  <div class="txt">
    {#if line.label !== null}
      <span class="lbl">{line.label}</span>
      <span class="leader" aria-hidden="true"></span>
    {/if}
    <span class="val"
      >{#key line.label}<RollingText text={line.value} />{#if line.detail !== ''}{@const gap = ' '}{gap}<span class="val-time"
            ><RollingText text={line.detail} /></span
          >{/if}{/key}</span
    >
  </div>
  {#if line.meterPercent !== null}
    <div class="meter"><i style:width="{line.meterPercent}%"></i></div>
  {/if}
</div>
