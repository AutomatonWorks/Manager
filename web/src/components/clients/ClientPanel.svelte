<script lang="ts">
  /* The PC on screen: its title line and its card. */
  import { untrack } from 'svelte';
  import ClientCard from './ClientCard.svelte';
  import ClientHead from './ClientHead.svelte';
  import type { ClientInfo } from '../../lib/api';
  import type { StageOpen, StageTarget } from '../../lib/clients/clients';
  import type { QueueStep } from '../../lib/dashboard/dashboardState.svelte';

  interface Props {
    client: ClientInfo;
    onsettings: (automatonId: string, account?: string) => void;
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
    onschedule: (steps: QueueStep[]) => void;
  }

  let { client, onsettings, onstage, onschedule }: Props = $props();

  let panelEl: HTMLDivElement | undefined = $state();

  // A write anywhere in here can reflow the card and shut an open <select> popup, so while a field inside it
  // has focus the panel holds completely still; the next poll picks up whatever it missed.
  let shown = $state.raw(untrack(() => client));
  $effect(() => {
    const next = client;
    const focused = document.activeElement;
    const holding = (panelEl !== undefined) && panelEl.contains(focused) && /^(SELECT|INPUT|TEXTAREA)$/.test(focused?.tagName ?? '');
    const switched = untrack(() => shown.clientId) !== next.clientId;
    if (switched || !holding) {
      shown = next;
    }
  });
</script>

<div class="client" bind:this={panelEl} data-testid="client-card">
  <ClientHead client={shown} />
  {#key shown.clientId}
    <ClientCard client={shown} {onsettings} {onstage} {onschedule} />
  {/key}
</div>
