<script lang="ts">
  /* A text whose changed digits roll over: up when the number grew, down when it shrank. At rest it reads and
     measures as plain text; the digit going out is a ::before, so the text on the page is always the new one. */
  import { untrack } from 'svelte';
  import { rollParts } from '../../../lib/motion/rollingText';

  let { text }: { text: string } = $props();

  let shown = untrack(() => text);
  let parts = $state.raw(rollParts(shown, shown));

  $effect.pre(() => {
    if (text !== shown) {
      parts = rollParts(shown, text);
      shown = text;
    }
  });
</script>

{#key parts}{#each parts as part, index (index)}{#if part.old === null}{part.text}{:else}<span class="roll" class:up={part.up} data-old={part.old}><span class="roll-new">{part.text}</span></span>{/if}{/each}{/key}

<style>
  /* clip-path, not overflow: overflow would move an inline-block's baseline */
  .roll {
    position: relative;
    display: inline-block;
    clip-path: inset(0);
    --roll-from: -100%;
    --roll-to: 100%;
  }

  .roll.up {
    --roll-from: 100%;
    --roll-to: -100%;
  }

  .roll-new {
    display: inline-block;
    animation: roll-in 0.45s ease both;
  }

  .roll::before {
    content: attr(data-old);
    position: absolute;
    inset: 0;
    animation: roll-out 0.45s ease both;
  }

  @keyframes roll-in {
    from {
      transform: translateY(var(--roll-from));
    }
  }

  @keyframes roll-out {
    to {
      transform: translateY(var(--roll-to));
    }
  }
</style>
