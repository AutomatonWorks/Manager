<script lang="ts">
  /* The toasts, newest in front: older ones peek out behind it, and pointing at them spreads the stack and holds it. */
  import { holdToasts, releaseToasts, toasts } from '../../lib/dialogs/dialogs.svelte';
  import { toastRise } from '../../lib/motion/transitions';

  const PEEK_PX = 8;
  const SHRINK = 0.05;
  const GAP_PX = 8;

  let heights = $state<Record<number, number>>({});

  function lift(depth: number): number {
    if (!toasts.held) {
      return depth * PEEK_PX;
    }
    return toasts.list.slice(0, depth).reduce((sum, entry) => sum + (heights[entry.id] ?? 0) + GAP_PX, 0);
  }
</script>

<div class="toasts" role="status" aria-live="polite" onpointerenter={holdToasts} onpointerleave={releaseToasts}>
  {#each toasts.list as entry, depth (entry.id)}
    <div
      class="toast"
      class:behind={(depth > 0) && !toasts.held}
      style:translate="0 {-lift(depth)}px"
      style:scale={toasts.held ? 1 : (1 - (depth * SHRINK))}
      style:z-index={-depth}
      bind:offsetHeight={heights[entry.id]}
      transition:toastRise
    >
      <span>{entry.text}</span>
    </div>
  {/each}
</div>
