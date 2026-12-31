<script lang="ts">
  import RunReportEntry from './RunReportEntry.svelte';
  import { accountGroups, duration, type Archive } from '../../lib/runs/report/history';
  import { gameName, type RunReport } from '../../lib/runs/report/runReport';

  let { report, files, download, errorsOnly }: {
    report: RunReport; files: Archive['files']; download: string; errorsOnly: boolean;
  } = $props();

  const groups = $derived(accountGroups(report, errorsOnly));
  const pending = $derived(report.entries.filter((entry) => !report.steps?.some((step) => step.step === entry.step)));

  function fileLabel(name: string): string {
    if (name.endsWith('.jpg')) {
      return 'Screenshot';
    }
    return name.endsWith('-errors.log') ? 'Error log' : 'Step log';
  }
</script>

{#each groups as group (group.first.step)}
  <section>
    <h3>{gameName(group.first.automaton)} {group.first.account}<time>{duration(group.elapsed)}</time></h3>
    {#each group.steps as step (step.step)}
      {@const entries = report.entries.filter((entry) => entry.step === step.step)}
      {@const attached = files.filter(({ name }) => name.startsWith('step-' + step.step + '-') || name === 'step-' + step.step + '.log')}
      <div class="meta">
        <span>Step {step.step}{group.steps.length > 1 ? ' (' + duration(step.endedAt - step.startedAt) + ')' : ''}</span>
        {#if step.version}<span>Game automaton {step.version}</span>{/if}
        {#if step.commonsVersion}<span>commons {step.commonsVersion}</span>{/if}
        {#each attached as file (file.name)}
          <a href={download + '?name=' + encodeURIComponent(file.name)} download>{fileLabel(file.name)}</a>
        {/each}
      </div>
      {#if !entries.length}<p>{step.mode}</p>{/if}
      {#if step.failed && !entries.some((entry) => entry.error || entry.items.some((item) => item.status === 'failed'))}
        <p class="problem">{step.reason}</p>
      {:else if !step.failed && step.outcome && step.outcome !== 'completed'}
        <p>Stopped</p>
      {/if}
      {#each entries as entry, index (index)}
        <RunReportEntry {entry} grouped />
      {/each}
    {/each}
  </section>
{/each}
{#each pending as entry, index (index)}
  {#if !errorsOnly || entry.error || entry.items.some((item) => item.status === 'failed')}
    <RunReportEntry {entry} />
  {/if}
{/each}
{#if errorsOnly && !groups.length && !pending.length}<p>No failed steps.</p>{/if}

<style>
  section { padding: 12px 0 4px; }
  section + section { border-top: 1px solid var(--line); }
  h3, .meta { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; overflow-wrap: anywhere; }
  h3 { margin: 0; font-size: 15px; }
  time { margin-left: auto; font-variant-numeric: tabular-nums; }
  time, .meta { font-size: 13px; font-weight: 400; color: var(--dim); }
  .meta, p { margin: 4px 0 8px; }
  .problem { color: var(--urgent); overflow-wrap: anywhere; }
  a { color: var(--fg); text-underline-offset: 3px; }
</style>
