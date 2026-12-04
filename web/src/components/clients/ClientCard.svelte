<script lang="ts">
  /* One client's card (Ultra's clients/card.js + header.js + tabs.js): avatar, name, remove, automaton badges, the
     state pill, the run facts, the Run / Queue / Schedules tabs and the row under them. The tabs carry their counts,
     so a full queue shows without opening it.

     Not ported yet, so shown disabled or empty where Ultra has them: the Schedules pane and Wake PC (Wake-on-LAN). */
  import { untrack } from 'svelte';
  import AutomatonBadges from './AutomatonBadges.svelte';
  import ControlRow from './ControlRow.svelte';
  import QueuePane from './QueuePane.svelte';
  import RunFacts from './RunFacts.svelte';
  import RunRow from './RunRow.svelte';
  import PendingFeature from '../shell/PendingFeature.svelte';
  import { errorText, forgetClient, type ClientInfo } from '../../lib/api';
  import { statePill, type StageOpen, type StageTarget } from '../../lib/clients';
  import { queueOf } from '../../lib/dashboardState.svelte';
  import { askConfirm, showMessage, toast } from '../../lib/dialogs.svelte';
  import { clock, refreshAfterAction } from '../../lib/live.svelte';
  import { runFacts } from '../../lib/runFacts';

  interface Props {
    client: ClientInfo;
    onsettings: (automatonId: string) => void;
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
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
  // the manager sends how long the run has been going; the start is placed on this browser's clock when it lands
  const facts = $derived(runFacts(shown, Date.now() / 1000));
  const queued = $derived(queueOf(shown.clientId).length);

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
</script>

<div class="card" bind:this={cardEl} data-testid="client-card">
  <h3>
    <span class="avatar">{name[0]?.toUpperCase() ?? '?'}</span>
    <span class="hostname">{name}</span>
    <button class="card-x" title="Force-remove from registry" aria-label="Force-remove from registry" onclick={remove}>&times;</button>
    <AutomatonBadges client={shown} />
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
      <button type="button" class="tab-btn card-tab" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}
        >{label}{#if (key === 'queue') && (queued > 0)} <span class="tab-count">{queued}</span>{/if}</button
      >
    {/each}
  </div>
  <div class="client-panes">
    <div class="client-pane" class:active={tab === 'run'}>
      <RunRow client={shown} {onsettings} {onstage} onqueued={() => (tab = 'queue')} />
    </div>
    <div class="client-pane" class:active={tab === 'queue'}>
      <QueuePane client={shown} {onstage} />
    </div>
    <div class="client-pane" class:active={tab === 'sched'}>
      <div class="queue-actions">
        <button disabled title={PHASE_6}>Schedule run</button>
        <button disabled title={PHASE_6}>Schedule queue</button>
      </div>
      <PendingFeature what="Schedules" phase="phase 6" />
    </div>
  </div>

  <ControlRow client={shown} />
</div>
