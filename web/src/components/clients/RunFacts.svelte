<script lang="ts">
  /* "Run: ZZZ-Automaton Do dailies - Claim mail - 4m 07s", or "Last run: ZZZ-Automaton completed". The
     timer ticks on the page clock from the run's own start, so the row is identical between polls. */
  import type { RunFact } from '../../lib/clients';
  import { elapsed } from '../../lib/format';
  import { clock } from '../../lib/live.svelte';

  let { facts }: { facts: RunFact[] } = $props();
</script>

<dl class="facts" data-testid="run-facts">
  {#each facts as fact (fact.automaton + fact.label)}
    <dt>{fact.label}</dt>
    <dd class={fact.cls}>
      {fact.automaton}
      {#if fact.cls === 'run-live'}
        <span class="run-step">{fact.text}</span>
        {#if fact.startedAt !== null}
          <span class="run-elapsed">{elapsed(clock.now - fact.startedAt)}</span>
        {/if}
      {:else}
        {fact.text}
      {/if}
    </dd>
  {/each}
</dl>
