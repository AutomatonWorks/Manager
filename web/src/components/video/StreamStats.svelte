<script lang="ts">
  /* The player's stats panel: bitrate, FPS, dropped frames and ping over the last minute, then the picture, the
     link and the data used. Mounted only while the panel is on, so a closed panel asks the browser for nothing. It
     sits outside the auto-hiding chrome: the numbers stay up while you watch. */
  import { onMount } from 'svelte';
  import Sparkline from './Sparkline.svelte';
  import { graphMax, keepLast } from '../../lib/video/statsHistory';
  import { audioLine, dataSize, linkLine, mbps, pictureLine, routeText } from '../../lib/video/statsText';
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
  let bitrates = $state<number[]>([]);
  let rates = $state<number[]>([]);
  let drops = $state<number[]>([]);
  let pings = $state<number[]>([]);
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
    pings = keepLast(pings, next.rttMs ?? 0);
  }

  onMount(() => {
    void sample();
    const timer = setInterval(() => void sample(), EVERY_MS);
    return () => clearInterval(timer);
  });
</script>

<div class="stream-stats" data-testid="stream-stats">
  <div class="stat bitrate">
    <div class="stat-head"><span>Bitrate</span><b>{figures ? `${mbps(figures.bitrate)} / ${mbps(ceiling)} Mbps` : '-'}</b></div>
    <Sparkline values={bitrates} max={graphMax(bitrates, 1_000_000)} />
  </div>
  <div class="stat fps">
    <div class="stat-head"><span>FPS</span><b>{figures ? `${Math.round(figures.fps)} / ${fps}` : '-'}</b></div>
    <Sparkline values={rates} max={fps * 1.1} />
  </div>
  <div class="stat dropped">
    <div class="stat-head"><span>Dropped</span><b>{figures ? `${figures.dropped.toFixed(1)}/s (${figures.droppedTotal})` : '-'}</b></div>
    <Sparkline values={drops} max={graphMax(drops, 5)} />
  </div>
  <div class="stat ping">
    <div class="stat-head"><span>Ping</span><b>{(ping === null) ? '-' : `${Math.round(ping)} ms`}</b></div>
    <Sparkline values={pings} max={graphMax(pings, 50)} fill={false} />
  </div>
  {#if figures}
    <div class="stat-foot">
      {[pictureLine(figures), linkLine(figures)].filter((part) => part !== '').join(' - ')}<br />
      {`Used ${dataSize(figures.usedBytes)}${(figures.route === null) ? '' : ' - '}`}{#if figures.route !== null}<span
          class="route"
          class:relay={figures.route === 'relay'}>{routeText(figures.route)}</span
        >{/if}
      {#if audioLine(figures) !== ''}<br />{audioLine(figures)}{/if}
    </div>
  {/if}
</div>
