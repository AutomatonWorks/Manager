<script lang="ts">
  /* The automatons as badges beside the hostname (Ultra's buildBadgeStrip/updateBadges): green while the PC sees the
     automaton's game open, amber when the game is stuck (a process left without a window: click to kill it) or the
     manifest is broken, greyed while the PC is offline. Then a "<name> not running" tag for each game opened without
     its automaton. The bubble (data-tip) says the rest. */
  import type { ClientInfo } from '../../lib/api';
  import { badgeClass, badgeTip, missingAutomatons } from '../../lib/clients/clientBadges';
  import { automatonLabels } from '../../lib/clients/clients';
  import { queueOf } from '../../lib/dashboard/dashboardState.svelte';
  import { nextRunFor } from '../../lib/schedule/scheduleRules';
  import { schedulesFor, scheduleStore } from '../../lib/schedule/schedules.svelte';
  import { activeSteps } from '../../lib/runs/queue/queueSteps';
  import { sendCmd } from '../../lib/runs/commands/runCommand';

  let { client }: { client: ClientInfo } = $props();

  const labels = $derived(automatonLabels(client.automatons));
  const missing = $derived(missingAutomatons(client));
  const queue = $derived(activeSteps(queueOf(client.clientId)));
  const schedules = $derived(schedulesFor(client.clientId));

  function killStuck(name: string): void {
    void sendCmd(client.clientId, 'close_game', { automaton: name }, `Kill ${name}'s stuck process on ${client.name || client.clientId}?`, 'Kill process');
  }

  function onKey(event: KeyboardEvent, name: string): void {
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      killStuck(name);
    }
  }
</script>

<span class="auto-badges" class:stale={!client.online}>
  {#each client.automatons as entry (entry.id)}
    {@const cls = badgeClass(entry, client.online)}
    {@const tip = badgeTip(entry, client, queue.filter((step) => step.automaton === entry.id).length, nextRunFor(schedules, entry.id, new Date(scheduleStore.now)))}
    {#if cls === 'stuck'}
      <span class="tag stuck" tabindex="0" role="button" data-tip={tip} onclick={() => killStuck(entry.id)} onkeydown={(event) => onKey(event, entry.id)}
        >{labels.get(entry.id)}</span
      >
    {:else}
      <!-- focusable so a keyboard can open the bubble, the way a hover does -->
      <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
      <span class="tag {cls}" tabindex="0" role="note" data-tip={tip}>{labels.get(entry.id)}</span>
    {/if}
  {/each}
  {#each missing as name (name)}
    <span class="tag no-auto">{name} not running</span>
  {/each}
</span>
