<script lang="ts">
  /* One client's card (Ultra's clients/card.js + header.js): avatar, name, remove, automaton badges, the state
     pill, the run facts, the Run / Queue / Schedules tabs and the row under them.

     Not ported yet, so shown disabled or empty where Ultra has them: the Queue and Schedules panes, Stop and
     Close game (phase 6), Watch (phase 7) and Log. Wake PC (Wake-on-LAN) and Start missing automaton (needs the
     agent to see games opened without their automaton) are phase 6 too. Ultra only showed Start missing
     automaton while something was missing; with no presence data yet it shows disabled while online. */
  import { untrack } from 'svelte';
  import AutomatonBadges from './AutomatonBadges.svelte';
  import RunFacts from './RunFacts.svelte';
  import RunRow from './RunRow.svelte';
  import PendingFeature from '../shell/PendingFeature.svelte';
  import { errorText, forgetClient, refusalText, sendCommand, type ClientInfo } from '../../lib/api';
  import { runFacts, statePill, type StageTarget } from '../../lib/clients';
  import { askConfirm, showMessage, toast } from '../../lib/dialogs.svelte';
  import { clock, refreshAfterAction } from '../../lib/live.svelte';

  interface Props {
    client: ClientInfo;
    onsettings: (automatonId: string) => void;
    onstage: (automatonId: string, target: StageTarget) => void;
  }

  let { client, onsettings, onstage }: Props = $props();

  type CardTab = 'run' | 'queue' | 'sched';
  const CARD_TABS: [CardTab, string][] = [
    ['run', 'Run'],
    ['queue', 'Queue'],
    ['sched', 'Schedules'],
  ];
  const PHASE_6 = 'Not ported yet (phase 6)';

  let tab = $state<CardTab>('run');

  let cardEl: HTMLDivElement | undefined = $state();
  let refreshing = $state(false);

  // A write anywhere in this card can reflow it and shut an open <select> popup, so while a field inside it
  // has focus the card holds completely still; the next poll picks up whatever it missed.
  let shown = $state.raw(untrack(() => client));
  $effect(() => {
    const next = client;
    const focused = document.activeElement;
    const holding = (cardEl !== undefined) && cardEl.contains(focused) && /^(SELECT|INPUT|TEXTAREA)$/.test(focused?.tagName ?? '');
    if (!holding) {
      shown = next;
    }
  });

  const name = $derived(shown.name || shown.clientId);
  const pill = $derived(statePill(shown, clock.now));
  const facts = $derived(runFacts(shown));

  async function remove(): Promise<void> {
    if (!(await askConfirm('Remove client?', `Force-remove ${name} from the registry?`, 'Remove'))) {
      return;
    }
    try {
      await forgetClient(shown.clientId);
      toast('removed');
      await refreshAfterAction();
    } catch (error) {
      await showMessage("Couldn't remove the client", errorText(error));
    }
  }

  // The client re-reads its automatons' manifests, then the whole dashboard reloads. An offline client has
  // nothing to re-read; the reload still happens.
  async function refresh(): Promise<void> {
    refreshing = true;
    try {
      if (shown.online) {
        const result = await sendCommand(shown.clientId, 'refresh', {});
        if (!result.ok) {
          await showMessage('Refresh failed', refusalText(result));
        }
      }
    } catch (error) {
      await showMessage('Refresh failed', errorText(error));
    } finally {
      await refreshAfterAction();
      refreshing = false;
    }
  }
</script>

<div class="card" bind:this={cardEl} data-testid="client-card">
  <h3>
    <span class="avatar">{name[0]?.toUpperCase() ?? '?'}</span>
    <span class="hostname">{name}</span>
    <button class="card-x" title="Force-remove from registry" aria-label="Force-remove from registry" onclick={remove}>&times;</button>
    <AutomatonBadges automatons={shown.automatons} online={shown.online} />
    <span class="meta">
      {#if !shown.online}
        <button class="primary wake-btn" disabled title="Wake-on-LAN is not ported yet (phase 6)">Wake PC</button>
      {/if}
      <span class="state-pill {pill.cls}">{pill.text}</span>
    </span>
  </h3>

  {#if facts.length > 0}
    <RunFacts {facts} />
  {/if}

  <div class="tabs card-tabs" role="tablist">
    {#each CARD_TABS as [key, label] (key)}
      <button type="button" class="tab-btn card-tab" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}>{label}</button>
    {/each}
  </div>
  <div class="client-panes">
    <div class="client-pane" class:active={tab === 'run'}>
      <RunRow client={shown} {onsettings} {onstage} />
    </div>
    <div class="client-pane" class:active={tab === 'queue'}>
      <PendingFeature what="The run queue" phase="phase 6" />
    </div>
    <div class="client-pane" class:active={tab === 'sched'}>
      <div class="queue-actions">
        <button disabled title={PHASE_6}>Schedule run</button>
        <button disabled title={PHASE_6}>Schedule queue</button>
      </div>
      <PendingFeature what="Schedules" phase="phase 6" />
    </div>
  </div>

  <div class="client-actions actions-row2">
    {#if shown.online}
      <button disabled title="Starting an automaton beside a game opened without it is not ported yet (phase 6)">Start missing automaton</button>
    {/if}
    <button class="danger" disabled title={PHASE_6}>Stop</button>
    <button disabled title={PHASE_6}>Close game</button>
    <button disabled title="Video is not ported yet (phase 7)">Watch</button>
    <button disabled title="The run log is not ported yet (phase 6)">Log</button>
    <button
      class="icon btn-refresh"
      class:busy={refreshing}
      disabled={refreshing}
      title="Refresh games, automatons and status now"
      aria-label="Refresh games, automatons and status now"
      onclick={refresh}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
        ><path d="M20 11a8 8 0 1 0-2.3 5.7" /><path d="M20 4v7h-7" /></svg
      >
    </button>
  </div>
</div>
