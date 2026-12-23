<script lang="ts">
  /* The clients section: which cards exist and in what order. Keyed by clientId, so each card is built once
     and only its changed fields are touched by a poll: an open <select> or a focused control survives. */
  import ClientCard from './ClientCard.svelte';
  import ScheduleModal from './ScheduleModal.svelte';
  import PairNotice from './PairNotice.svelte';
  import AutomatonSettingsModal from '../settings/AutomatonSettingsModal.svelte';
  import PresetStageModal from '../stage/PresetStageModal.svelte';
  import StageSelectModal from '../stage/StageSelectModal.svelte';
  import { clientsCount, type StageOpen, type StageTarget } from '../../lib/clients/clients';
  import type { QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { live } from '../../lib/dashboard/live.svelte';

  interface SettingsTarget {
    clientId: string;
    automatonId: string;
  }

  interface StageModalTarget extends SettingsTarget {
    target: StageTarget;
    open: StageOpen;
  }

  let settingsTarget = $state<SettingsTarget | null>(null);
  let stageModal = $state<StageModalTarget | null>(null);
  let scheduleTarget = $state<{ clientId: string; steps: QueueStep[] } | null>(null);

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
  <div class="section-head">
    <h2>Clients</h2>
    <span class="count" data-testid="clients-count">{clientsCount(live.clients)}</span>
  </div>
  {#each live.pairs as pair (pair.id)}
    <PairNotice {pair} />
  {/each}
  <div id="clients">
    {#if live.clients.length === 0}
      <div class="empty clients-empty">No clients yet. Open the client on your PC.</div>
    {/if}
    {#each live.clients as client (client.clientId)}
      <ClientCard
        {client}
        onsettings={(automatonId) => (settingsTarget = { clientId: client.clientId, automatonId })}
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
    {/each}
  </div>
</section>

{#if settingsTarget !== null}
  <AutomatonSettingsModal
    clientId={settingsTarget.clientId}
    automatonId={settingsTarget.automatonId}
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
  {#key stageModal}
  {#if stageModal.target.amountPicker}
    <StageSelectModal
      clientId={stageModal.clientId}
      hostname={stageClient.name || stageClient.clientId}
      entry={stageEntry}
      target={stageModal.target}
      onFinish={stageModal.open.onFinish}
      launchAccount={stageModal.open.launchAccount}
      queue={stageModal.open.queue}
      onclose={() => (stageModal = null)}
    />
  {:else}
    <PresetStageModal
      clientId={stageModal.clientId}
      hostname={stageClient.name || stageClient.clientId}
      entry={stageEntry}
      target={stageModal.target}
      onFinish={stageModal.open.onFinish}
      launchAccount={stageModal.open.launchAccount}
      queue={stageModal.open.queue}
      onclose={() => (stageModal = null)}
    />
  {/if}
  {/key}
{/if}
