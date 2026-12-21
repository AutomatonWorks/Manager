<script lang="ts">
  /* One client's card (Ultra's clients/card.js + header.js + tabs.js): avatar, name (which sets the MAC Wake-on-LAN
     targets), remove, automaton badges, Wake PC and the state pill, the run facts, the Run / Queue / Schedules tabs
     and the row under them. The tabs carry their counts, so a full queue shows without opening it. */
  import { untrack } from 'svelte';
  import AutomatonBadges from './AutomatonBadges.svelte';
  import ControlRow from './ControlRow.svelte';
  import PowerMenu from './PowerMenu.svelte';
  import QueuePane from './QueuePane.svelte';
  import RunFacts from './RunFacts.svelte';
  import RunRow from './RunRow.svelte';
  import SchedulesPane from './SchedulesPane.svelte';
  import { errorText, forgetClient, saveWolMac, type ClientInfo } from '../../lib/api';
  import { warmAutomaton } from '../../lib/clients/automatonCache';
  import { pcOn, statePill, type StageOpen, type StageTarget } from '../../lib/clients/clients';
  import { board, queueOf, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { askConfirm, askInput, showMessage, toast } from '../../lib/dialogs/dialogs.svelte';
  import { clock, live, refreshAfterAction, refreshAll } from '../../lib/dashboard/live.svelte';
  import { runFacts } from '../../lib/runs/commands/runFacts';
  import { currentPick } from '../../lib/runs/commands/runPick';
  import { schedulesFor } from '../../lib/schedule/schedules.svelte';
  import { wakeAndWatch } from '../../lib/controls/wake';

  interface Props {
    client: ClientInfo;
    onsettings: (automatonId: string) => void;
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
    onschedule: (steps: QueueStep[]) => void;
  }

  let { client, onsettings, onstage, onschedule }: Props = $props();

  type CardTab = 'run' | 'queue' | 'sched';
  const CARD_TABS: [CardTab, string][] = [
    ['run', 'Run'],
    ['queue', 'Queue'],
    ['sched', 'Schedules'],
  ];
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
  const scheduled = $derived(schedulesFor(shown.clientId).length);
  const counts = $derived<Record<CardTab, number>>({ run: 0, queue: queued, sched: scheduled });
  // a MAC set here wins over the one the agent reports
  const effectiveMac = $derived(live.wolMacs[shown.clientId] || shown.mac || '');

  // The pointer reaching the card is the cue the user is about to run something: what the Run click on the picked
  // automaton will read starts loading while the pointer is on its way there. A listener, not a template handler:
  // hovering is no interaction, so the card keeps no ARIA role for it.
  function warm(): void {
    if (shown.online) {
      warmAutomaton(shown.clientId, currentPick(shown, board.selection[shown.clientId] ?? {}).entry);
    }
  }

  $effect(() => {
    const element = cardEl;
    element?.addEventListener('pointerenter', warm);
    return () => element?.removeEventListener('pointerenter', warm);
  });

  async function editMac(): Promise<void> {
    const value = await askInput(
      `WoL MAC for ${name}`,
      `Current MAC address used: ${effectiveMac || '(none yet)'}`,
      live.wolMacs[shown.clientId] ?? '',
      { mac: true },
    );
    if (value === null) {
      return;
    }
    try {
      await saveWolMac(shown.clientId, value.trim());
      toast('MAC saved');
      void refreshAll();
    } catch (error) {
      await showMessage("Couldn't save the MAC", errorText(error));
    }
  }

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
    <button
      class="icon quiet mac-btn"
      title="Wake-on-LAN MAC: overrides the one the client reports, useful when it reports a virtual adapter"
      aria-label="Wake-on-LAN MAC"
      onclick={() => void editMac()}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
        ><rect x="9" y="2" width="6" height="6" rx="1" /><rect x="2" y="16" width="6" height="6" rx="1" /><rect x="16" y="16" width="6" height="6" rx="1" /><path
          d="M12 8v4M5 16v-2h14v2"
        /></svg
      >
    </button>
    <button class="card-x" title="Force-remove from registry" aria-label="Force-remove from registry" onclick={remove}>&times;</button>
    <AutomatonBadges client={shown} />
    <span class="meta">
      {#if !shown.online && effectiveMac && !pcOn(shown)}
        <!-- the only thing to do with a machine that is off, so the loudest control on the card -->
        <button class="primary wake-btn" title="Send a WoL magic packet to {effectiveMac}" onclick={() => void wakeAndWatch(shown.clientId, name)}>Wake PC</button>
      {/if}
      <PowerMenu client={shown} />
      <span class="state-pill {pill.cls}">{pill.text}</span>
    </span>
  </h3>

  {#if facts.length > 0}
    <RunFacts {facts} />
  {/if}

  <div class="tabs card-tabs" role="tablist">
    {#each CARD_TABS as [key, label] (key)}
      <button type="button" class="tab-btn card-tab" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}
        >{label}{#if counts[key] > 0} <span class="tab-count">{counts[key]}</span>{/if}</button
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
      <SchedulesPane client={shown} {onschedule} />
    </div>
  </div>

  <ControlRow client={shown} />
</div>
