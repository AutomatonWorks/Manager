<script lang="ts">
  /* One of the stats panel's graphs: the last HISTORY seconds, the newest at the right edge. The line takes its
     colour from the element's `color`. */
  import { HISTORY } from '../../lib/video/statsHistory';

  let { values, max, fill = true }: { values: number[]; max: number; fill?: boolean } = $props();

  const WIDTH = 200;
  const HEIGHT = 22;
  const STEP = WIDTH / (HISTORY - 1);

  const points = $derived(
    values
      .map((value, index) => {
        const x = (HISTORY - values.length + index) * STEP;
        const y = HEIGHT - 1 - ((Math.min(value, max) / max) * (HEIGHT - 2));
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' '),
  );
  const firstX = $derived((HISTORY - values.length) * STEP);
</script>

<svg class="spark" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="none" aria-hidden="true">
  {#if values.length > 1}
    {#if fill}
      <polygon points="{firstX},{HEIGHT} {points} {WIDTH},{HEIGHT}" fill="currentColor" opacity="0.18" />
    {/if}
    <polyline {points} fill="none" stroke="currentColor" stroke-width="1.5" vector-effect="non-scaling-stroke" />
  {/if}
</svg>
