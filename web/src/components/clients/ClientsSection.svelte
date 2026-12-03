<script lang="ts">
  /* The clients section: which cards exist and in what order. Keyed by clientId, so each card is built once
     and only its changed fields are touched by a poll: an open <select> or a focused control survives. */
  import ClientCard from './ClientCard.svelte';
  import AutomatonSettingsModal from '../settings/AutomatonSettingsModal.svelte';
  import { clientsCount } from '../../lib/clients';
  import { live } from '../../lib/live.svelte';

  interface SettingsTarget {
    clientId: string;
    automatonId: string;
  }

  let settingsTarget = $state<SettingsTarget | null>(null);

  // the modal follows the live client, so a PC going offline greys it out while it is open
  const settingsClient = $derived(
    settingsTarget === null ? undefined : live.clients.find((client) => client.clientId === settingsTarget?.clientId),
  );
</script>

<section id="clientsSection">
  <div class="section-head">
    <h2>Clients</h2>
    <span class="count" data-testid="clients-count">{clientsCount(live.clients)}</span>
  </div>
  <div id="clients">
    {#if live.clients.length === 0}
      <div class="empty clients-empty">No clients yet. Open the client on your PC.</div>
    {/if}
    {#each live.clients as client (client.clientId)}
      <ClientCard {client} onsettings={(automatonId) => (settingsTarget = { clientId: client.clientId, automatonId })} />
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
