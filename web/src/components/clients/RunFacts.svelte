<script lang="ts">
  /* "Run: ZZZ-Automaton step 2/3 - 4m 07s" with the queue's meter, or "Last run: halted (reason)". The timer ticks
     on the page clock from the run's own start, so the row is identical between polls. It sits beside the tabs when
     there is room; a failure keeps its own line, because its reason can be long. */
  import type { RunFact } from '../../lib/runs/commands/runFacts';
  import { elapsed } from '../../lib/format';
  import { clock } from '../../lib/dashboard/live.svelte';

  let { facts }: { facts: RunFact[] } = $props();
</script>

<dl class="facts" class:own-line={facts.some((fact) => fact.cls === 'run-halted')} data-testid="run-facts">
  {#each facts as fact (fact.label)}
    <dt class:run-now={fact.cls === 'run-live'}>{fact.label}</dt>
    <dd class={fact.cls}>
      {#if fact.automaton}{fact.automaton} {/if}
      {#if fact.cls === 'run-live'}
        <span class="run-step">{fact.text}</span>
        {#if fact.startedAt !== null}
          <span class="run-elapsed">{elapsed(clock.now - fact.startedAt)}</span>
        {/if}
        {#if fact.progress !== null}
          <div class="meter"><i style:width="{fact.progress}%"></i></div>
        {/if}
      {:else}
        {fact.text}
      {/if}
    </dd>
  {/each}
</dl>
