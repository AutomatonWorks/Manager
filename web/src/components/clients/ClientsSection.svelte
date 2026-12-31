<script lang="ts">
  /* The clients section: one PC at a time, picked in its title line (ClientPicker). Its card is built once and only its
     changed fields are touched by a poll: an open <select> or a focused control survives. */
  import ClientPanel from './ClientPanel.svelte';
  import ScheduleModal from './ScheduleModal.svelte';
  import PairNotice from './PairNotice.svelte';
  import SkeletonCards from '../ui/loading/SkeletonCards.svelte';
  import AutomatonSettingsModal from '../settings/AutomatonSettingsModal.svelte';
  import HsrStageModal from '../stage/HsrStageModal.svelte';
  import PresetStageModal from '../stage/PresetStageModal.svelte';
  import StageSelectModal from '../stage/StageSelectModal.svelte';
  import { chosenClient } from '../../lib/clients/clientChoice';
  import { clientChoice, showClient } from '../../lib/clients/clientChoice.svelte';
  import type { StageOpen, StageTarget } from '../../lib/clients/clients';
  import type { QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { live } from '../../lib/dashboard/live.svelte';
  import { openEndedQueue } from '../../lib/runs/report/endedQueue';

  const STAGE_MODALS = { zzz: StageSelectModal, hsr: HsrStageModal, preset: PresetStageModal };

  interface SettingsTarget {
    clientId: string;
    automatonId: string;
  }

  interface StageModalTarget extends SettingsTarget {
    target: StageTarget;
    open: StageOpen;
  }

  let settingsTarget = $state<(SettingsTarget & { account?: string }) | null>(null);
  let stageModal = $state<StageModalTarget | null>(null);
  let scheduleTarget = $state<{ clientId: string; steps: QueueStep[] } | null>(null);

  const current = $derived(chosenClient(live.clients, clientChoice.saved, clientChoice.pinned));
  $effect(() => {
    if (current !== undefined) {
      showClient(current);
    }
  });
  // every poll brings a new list
  $effect(() => {
    void openEndedQueue(live.clients, current);
  });

  // the modal follows the live client, so a PC going offline greys it out while it is open
  const settingsClient = $derived(
    settingsTarget === null ? undefined : live.clients.find((client) => client.clientId === settingsTarget?.clientId),
  );
  const stageClient = $derived(
    stageModal === null ? undefined : live.clients.find((client) => client.clientId === stageModal?.clientId),
  );
  const scheduleClient = $derived(
    scheduleTarget === null ? undefined : live.clients.find((client) => client.clientId === scheduleTarget?.clientId),
  );
  const stageEntry = $derived(stageClient?.automatons.find((entry) => entry.id === stageModal?.automatonId));
</script>

<section id="clientsSection">
  {#each live.pairs as pair (pair.id)}
    <PairNotice {pair} />
  {/each}
  {#if current === undefined}
    <div class="section-head"><h2>Clients</h2></div>
  {/if}
  <div id="clients">
    {#if !live.booted}
      <SkeletonCards count={1} lines={4} />
    {:else if current === undefined}
      <div class="empty clients-empty">No clients yet. Open the client on your PC.</div>
    {:else}
      {@const client = current}
      <ClientPanel
        {client}
        onsettings={(automatonId, account) => (settingsTarget = { clientId: client.clientId, automatonId, account })}
        onstage={(automatonId, target, open) => {
          // a second request replaces an open one, which counts as cancelled
          stageModal?.open.queue?.resolve(null);
          stageModal = { clientId: client.clientId, automatonId, target, open };
        }}
        onschedule={(steps) => {
          // the steps are frozen as they stand: editing the card's queue afterwards does not rewrite a saved schedule
          if (steps.length === 0) {
            void showMessage('Nothing to schedule', 'Pick an automaton and a mode first, or stage a queue.');
            return;
          }
          scheduleTarget = { clientId: client.clientId, steps };
        }}
      />
    {/if}
  </div>
</section>

{#if settingsTarget !== null}
  <AutomatonSettingsModal
    clientId={settingsTarget.clientId}
    automatonId={settingsTarget.automatonId}
    initialAccount={settingsTarget.account}
    client={settingsClient}
    onclose={() => (settingsTarget = null)}
  />
{/if}

{#if (scheduleTarget !== null) && (scheduleClient !== undefined)}
  {#key scheduleTarget}
    <ScheduleModal
      client={scheduleClient}
      initialSteps={scheduleTarget.steps}
      onstage={(automatonId, target, open) => {
        stageModal?.open.queue?.resolve(null);
        stageModal = { clientId: scheduleClient.clientId, automatonId, target, open };
      }}
      onclose={() => (scheduleTarget = null)}
    />
  {/key}
{/if}

{#if (stageModal !== null) && (stageClient !== undefined) && (stageEntry !== undefined)}
  {@const StageModal = STAGE_MODALS[stageModal.target.modal]}
  {#key stageModal}
    <StageModal
      clientId={stageModal.clientId}
      hostname={stageClient.name || stageClient.clientId}
      entry={stageEntry}
      target={stageModal.target}
      onFinish={stageModal.open.onFinish}
      launchAccount={stageModal.open.launchAccount}
      queue={stageModal.open.queue}
      onclose={() => (stageModal = null)}
    />
  {/key}
{/if}
