<script lang="ts">
  /* The player's stats panel: bitrate, FPS, dropped frames and ping over the last minute, then the picture, the
     link and the data used. Mounted only while the panel is on, so a closed panel asks the browser for nothing. It
     sits outside the auto-hiding chrome: the numbers stay up while you watch. */
  import { onMount } from 'svelte';
  import Sparkline from './Sparkline.svelte';
  import { graphMax, keepLast, type Point } from '../../lib/video/statsHistory';
  import { dataSize, footRows, mbps, routeText } from '../../lib/video/statsText';
  import { readSample, streamFigures, type StatsSample, type StreamFigures } from '../../lib/video/streamStats';

  interface Props {
    read: () => Promise<RTCStatsReport | null>;
    /** the FPS pick */
    fps: number;
    /** the Bitrate pick's ceiling, bits per second */
    ceiling: number;
  }

  let { read, fps, ceiling }: Props = $props();

  const EVERY_MS = 1000;

  let figures = $state<StreamFigures | null>(null);
  let bitrates = $state<Point[]>([]);
  let rates = $state<Point[]>([]);
  let drops = $state<Point[]>([]);
  let pings = $state<Point[]>([]);
  let previous: StatsSample | null = null;

  const ping = $derived(figures?.rttMs ?? null);

  async function sample(): Promise<void> {
    const report = await read();
    const now = (report === null) ? null : readSample(report, performance.now());
    if (now === null) {
      return;
    }
    const next = streamFigures(previous, now);
    previous = now;
    figures = next;
    if (next.fresh) {
      return;
    }
    bitrates = keepLast(bitrates, next.bitrate);
    rates = keepLast(rates, next.fps);
    drops = keepLast(drops, next.dropped);
    pings = keepLast(pings, next.rttMs);
  }

  onMount(() => {
    void sample();
    const timer = setInterval(() => void sample(), EVERY_MS);
    return () => clearInterval(timer);
  });
</script>

{#snippet reading(current: string, rest = '')}
  <div class="stat-value"><b>{current}</b>{#if rest !== ''}<span>{` ${rest}`}</span>{/if}</div>
{/snippet}

<div class="stream-stats" data-testid="stream-stats">
  <div class="stat bitrate">
    <div class="stat-head">
      <span>Bitrate</span>
      {#if figures}{@render reading(mbps(figures.bitrate), `/ ${mbps(ceiling)} Mbps`)}{:else}{@render reading('-')}{/if}
    </div>
    <Sparkline values={bitrates} max={graphMax(bitrates, 1_000_000)} />
  </div>
  <div class="stat fps">
    <div class="stat-head">
      <span>FPS</span>
      {#if figures}{@render reading(String(Math.round(figures.fps)), `/ ${fps}`)}{:else}{@render reading('-')}{/if}
    </div>
    <Sparkline values={rates} max={fps * 1.1} />
  </div>
  <div class="stat dropped">
    <div class="stat-head">
      <span>Dropped</span>
      {#if figures}{@render reading(`${figures.dropped.toFixed(1)}/s`, `${figures.droppedTotal} total`)}{:else}{@render reading('-')}{/if}
    </div>
    <Sparkline values={drops} max={graphMax(drops, 5)} />
  </div>
  <div class="stat ping">
    <div class="stat-head">
      <span>Ping</span>
      {@render reading((ping === null) ? '-' : `${Math.round(ping)} ms`)}
    </div>
    <Sparkline values={pings} max={graphMax(pings, 50)} fill={false} />
  </div>
  {#if figures}
    <div class="stat-foot">
      {#each footRows(figures) as row (row.left)}
        <div class="stat-row"><span>{row.left}</span><span>{row.right}</span></div>
      {/each}
      <div class="stat-row">
        <span>Used {dataSize(figures.usedBytes)}</span>
        {#if figures.route !== null}<span class="route" class:relay={figures.route === 'relay'}>{routeText(figures.route)}</span>{/if}
      </div>
    </div>
  {/if}
</div>
