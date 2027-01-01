<script lang="ts">
  import { weeklyStats, type Summary } from '../../lib/runs/report/history';
  import { gameName } from '../../lib/runs/report/runReport';
  let { runs }: { runs: Summary[] } = $props();
  const stats = $derived(weeklyStats(runs));
</script>

{#if stats.length}
  <table>
    <thead>
      <tr>
        <th scope="col">Game</th>
        <th scope="col" class="number">Steps</th>
        <th scope="col" class="number">Failed</th>
        <th scope="col" class="number">Success</th>
        <th scope="col" class="number">Avg. time</th>
      </tr>
    </thead>
    {#each stats as stat (stat.game)}
      <tbody>
        <tr>
          <th scope="row">{gameName(stat.game)}</th>
          <td class="number" data-label="Steps">{stat.count}</td>
          <td class="number" class:urgent={stat.failed > 0} data-label="Failed">{stat.failed}</td>
          <td class="number" data-label="Success">{stat.success}%</td>
          <td class="number" data-label="Avg. time">{stat.average}</td>
        </tr>
        {#if stat.errors.length}
          <tr>
            <td class="reasons" colspan="5">
              <details open>
                <summary>Failure reasons</summary>
                <ul>
                  {#each stat.errors as [reason, count] (reason)}
                    <li><span class="times urgent">{count}&times;</span> <span class="reason">{reason}</span></li>
                  {/each}
                </ul>
              </details>
            </td>
          </tr>
        {/if}
      </tbody>
    {/each}
  </table>
{:else}
  <p>No completed steps in the last 7 days.</p>
{/if}

<style>
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  tbody { border-top: 1px solid var(--line); }
  th, td { padding: 8px 0; text-align: left; vertical-align: baseline; }
  thead th { color: var(--heading); font-weight: 600; }
  tbody th { font-weight: 700; overflow-wrap: anywhere; }
  .number { padding-left: 16px; text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
  .urgent { color: var(--urgent); }
  .reasons { padding-top: 0; font-size: 13px; }
  summary { width: fit-content; color: var(--dim); cursor: pointer; }
  ul { margin: 4px 0 0; padding: 0; list-style: none; }
  li { display: flex; gap: 8px; padding: 2px 0; }
  .times { flex: none; min-width: 3ch; text-align: right; font-weight: 700; font-variant-numeric: tabular-nums; }
  .reason { min-width: 0; overflow-wrap: anywhere; }
  p { margin: 8px 0; color: var(--dim); font-size: 13px; }

  @media (max-width: 640px) {
    table, tbody { display: block; }
    thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
    tbody { padding: 10px 0; }
    tbody tr { display: grid; grid-template-columns: repeat(4, auto); justify-content: space-between; gap: 4px 8px; }
    tbody th, tbody .reasons { grid-column: 1 / -1; }
    tbody th, tbody .number, tbody .reasons { padding: 0; }
    tbody tr + tr { margin-top: 8px; }
    tbody .number::before { content: attr(data-label); display: block; color: var(--dim); font-size: 13px; }
  }
</style>
