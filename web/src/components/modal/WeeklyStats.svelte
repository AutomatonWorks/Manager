<script lang="ts">
  import { weeklyStats, type Summary } from '../../lib/runs/report/history';
  import { gameName } from '../../lib/runs/report/runReport';
  let { runs }: { runs: Summary[] } = $props();
  const stats = $derived(weeklyStats(runs));
</script>

<h3>Last 7 days</h3>
{#each stats as stat (stat.game)}
  <section>
    <strong>{gameName(stat.game)}</strong>
    <div>
      <span>{stat.count} {stat.count === 1 ? 'step' : 'steps'}</span>
      <span>{stat.success}% successful</span>
      <span>{stat.average} average</span>
    </div>
    {#each stat.errors as [reason, count] (reason)}
      <p><b>{count}</b> {reason}</p>
    {/each}
  </section>
{:else}
  <p>No completed steps in the last 7 days.</p>
{/each}

<style>
  h3 { font-size: 16px; }
  section { border-top: 1px solid var(--line); padding: 12px 0; }
  div, p { display: flex; flex-wrap: wrap; gap: 4px 16px; font-variant-numeric: tabular-nums; margin: 4px 0; }
  p { color: var(--dim); font-size: 13px; overflow-wrap: anywhere; }
  b { color: var(--urgent); }
</style>
