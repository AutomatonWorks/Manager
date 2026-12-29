<script lang="ts">
  /* The card of the PC on screen (Ultra's clients/card.js + tabs.js): the Run / Queue / Schedules tabs with the run facts
     beside them, and the row under them. The tabs carry their counts, so a full queue shows without opening it. */
  import { tick } from 'svelte';
  import ControlRow from './ControlRow.svelte';
  import QueuePane from './QueuePane.svelte';
  import RunFacts from './RunFacts.svelte';
  import RunRow from './RunRow.svelte';
  import SchedulesPane from './SchedulesPane.svelte';
  import type { ClientInfo } from '../../lib/api';
  import { warmAutomaton } from '../../lib/clients/automatonCache';
  import type { StageOpen, StageTarget } from '../../lib/clients/clients';
  import { pulse } from '../../lib/motion/feedback';
  import { slidingTabs } from '../../lib/motion/slidingTabs';
  import { board, queueOf, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { runFacts } from '../../lib/runs/commands/runFacts';
  import { currentPick } from '../../lib/runs/commands/runPick';
  import { activeSteps } from '../../lib/runs/queue/queueSteps';
  import { schedulesFor } from '../../lib/schedule/schedules.svelte';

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
  const countEls = $state<Partial<Record<CardTab, HTMLElement | null>>>({});

  // the manager sends how long the run has been going; the start is placed on this browser's clock when it lands
  const facts = $derived(runFacts(client, Date.now() / 1000));
  const queue = $derived(queueOf(client.clientId));
  const active = $derived(activeSteps(queue).length);
  const scheduled = $derived(schedulesFor(client.clientId).length);
  const counts = $derived<Record<CardTab, string>>({
    run: '',
    queue: active === queue.length ? countText(active) : `${active}/${queue.length}`,
    sched: countText(scheduled),
  });

  function countText(count: number): string {
    return count > 0 ? String(count) : '';
  }

  /** The Queue tab on the FIRST step only: every time would send the user back to Run for the next one. */
  async function queued(first: boolean): Promise<void> {
    if (first) {
      tab = 'queue';
    }
    await tick();
    pulse(countEls.queue);
  }

  // The pointer reaching the card is the cue the user is about to run something: what the Run click on the picked
  // automaton will read starts loading while the pointer is on its way there. A listener, not a template handler:
  // hovering is no interaction, so the card keeps no ARIA role for it.
  function warm(): void {
    if (client.online) {
      warmAutomaton(client.clientId, currentPick(client, board.selection[client.clientId] ?? {}).entry);
    }
  }

  $effect(() => {
    const element = cardEl;
    element?.addEventListener('pointerenter', warm);
    return () => element?.removeEventListener('pointerenter', warm);
  });
</script>

<div class="card" bind:this={cardEl}>
  <div class="card-top">
    <div class="tabs card-tabs" role="tablist" {@attach slidingTabs}>
      {#each CARD_TABS as [key, label] (key)}
        <button type="button" class="tab-btn card-tab" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}
          >{label}{#if counts[key]} <span class="tab-count" bind:this={countEls[key]}>{counts[key]}</span>{/if}</button
        >
      {/each}
    </div>
    {#if facts.length > 0}
      <RunFacts {facts} />
    {/if}
  </div>
  <div class="client-panes">
    <div class="client-pane" class:active={tab === 'run'}>
      <RunRow {client} {onsettings} {onstage} onqueued={(first) => void queued(first)} />
    </div>
    <div class="client-pane" class:active={tab === 'queue'}>
      <QueuePane {client} {onstage} />
    </div>
    <div class="client-pane" class:active={tab === 'sched'}>
      <SchedulesPane {client} {onschedule} />
    </div>
  </div>

  <ControlRow {client} />
</div>
