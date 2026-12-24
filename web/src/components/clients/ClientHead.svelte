<script lang="ts">
  /* The Clients heading and the title of the PC on screen, on one line: how many are online, the picker, the MAC
     Wake-on-LAN targets, remove, the automaton badges, Wake PC, the power menu and the state pill. */
  import AutomatonBadges from './AutomatonBadges.svelte';
  import ClientPicker from './ClientPicker.svelte';
  import PowerMenu from './PowerMenu.svelte';
  import { errorText, forgetClient, saveWolMac, type ClientInfo } from '../../lib/api';
  import { clientsCount, pcOn, statePill } from '../../lib/clients/clients';
  import { wakeAndWatch } from '../../lib/controls/wake';
  import { clock, live, refreshAfterAction, refreshAll } from '../../lib/dashboard/live.svelte';
  import { askConfirm, askInput, showMessage, toast } from '../../lib/dialogs/dialogs.svelte';

  let { client }: { client: ClientInfo } = $props();

  const name = $derived(client.name || client.clientId);
  const pill = $derived(statePill(client, clock.now));
  // a MAC set here wins over the one the agent reports
  const effectiveMac = $derived(live.wolMacs[client.clientId] || client.mac || '');

  async function editMac(): Promise<void> {
    const clientId = client.clientId;
    const value = await askInput(
      `Wake on LAN MAC address for ${name}`,
      `Current MAC address used: ${effectiveMac || '(none yet)'}`,
      live.wolMacs[clientId] ?? '',
      { mac: true },
    );
    if (value === null) {
      return;
    }
    try {
      await saveWolMac(clientId, value.trim());
      toast('MAC saved');
      void refreshAll();
    } catch (error) {
      await showMessage("Couldn't save the MAC", errorText(error));
    }
  }

  async function remove(): Promise<void> {
    const clientId = client.clientId;
    if (!(await askConfirm('Remove client?', `Force-remove ${name} from the registry?`, 'Remove'))) {
      return;
    }
    try {
      await forgetClient(clientId);
      toast('removed');
      await refreshAfterAction();
    } catch (error) {
      await showMessage("Couldn't remove the client", errorText(error));
    }
  }
</script>

<div class="client-head">
  <h2 class="clients-title">Clients <span class="count" data-testid="clients-count">{clientsCount(live.clients)}</span></h2>
  <div class="client-bar">
    <ClientPicker {client} />
    <button
      class="icon mac-btn"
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
    <button class="icon card-x" title="Force-remove from registry" aria-label="Force-remove from registry" onclick={remove}>&times;</button>
    <AutomatonBadges {client} />
    <span class="meta">
      {#if !client.online && effectiveMac && !pcOn(client)}
        <!-- the only thing to do with a machine that is off, so the loudest control on the card -->
        <button class="primary wake-btn" title="Send a WoL magic packet to {effectiveMac}" onclick={() => void wakeAndWatch(client.clientId, name)}>Wake PC</button>
      {/if}
      <PowerMenu {client} />
      <span class="state-pill {pill.cls}">{pill.text}</span>
    </span>
  </div>
</div>
