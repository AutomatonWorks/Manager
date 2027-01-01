<script lang="ts">
  /* One of the stats panel's graphs: the last HISTORY seconds, the newest at the right edge. The line takes its
     colour from the element's `color`. */
  import { graphSegments, type Spot } from '../../lib/video/graphSegments';
  import type { Point } from '../../lib/video/statsHistory';

  let { values, max, fill = true }: { values: Point[]; max: number; fill?: boolean } = $props();

  const WIDTH = 200;
  const HEIGHT = 22;

  const segments = $derived(graphSegments(values, max, { width: WIDTH, height: HEIGHT }));

  function pointList(segment: Spot[]): string {
    return segment.map((spot) => `${spot.x.toFixed(1)},${spot.y.toFixed(1)}`).join(' ');
  }
</script>

<svg class="spark" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="none" aria-hidden="true">
  {#each segments as segment, index (index)}
    {@const points = pointList(segment)}
    {#if fill}
      <polygon
        points="{segment[0].x.toFixed(1)},{HEIGHT} {points} {segment[segment.length - 1].x.toFixed(1)},{HEIGHT}"
        fill="currentColor"
        opacity="0.18"
      />
    {/if}
    <polyline {points} fill="none" stroke="currentColor" stroke-width="1.5" vector-effect="non-scaling-stroke" />
  {/each}
</svg>
