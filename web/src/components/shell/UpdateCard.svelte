<script lang="ts">
  /* The "update available" card in the corner: the server's own image (when it runs in a container), every
     online PC whose Windows app has a newer release, and every automaton a PC has behind its latest release.
     Dismissals follow the dashboard across devices. Temporary hiding lasts for this page only. */
  import { onMount } from 'svelte';
  import { errorText } from '../../lib/api';
  import { board } from '../../lib/dashboard/dashboardState.svelte';
  import { live, refreshAfterAction } from '../../lib/dashboard/live.svelte';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import {
    dismissUpdates, fetchAutomatonReleases, fetchServerUpdate, startClientUpdate, type AutomatonReleases,
    type ServerUpdate,
  } from '../../lib/updates/updateApi';
  import { dismissalsFor, updateLines, type UpdateLine } from '../../lib/updates/updates';

  const CHECK_MS = 30 * 60 * 1000;

  let server = $state<ServerUpdate | null>(null);
  let releases = $state<AutomatonReleases | null>(null);
  let hidden = $state(false);
  // PCs just told to update, until the next poll says how it is going; and what a PC answered when it refused
  let sent = $state<string[]>([]);
  let refusals = $state<Record<string, string>>({});
  // Hide a dismissal immediately, even while a previous poll is still in flight.
  let dismissedHere = $state<string[]>([]);

  const lines = $derived(board.dismissedUpdates === null ? [] : updateLines(server, live.clients, releases, board.dismissedUpdates)
    .filter((line) => !dismissedHere.includes(lineKey(line))));

  function lineKey(line: UpdateLine): string {
    return `${line.id} ${line.latest}`;
  }

  async function check(): Promise<void> {
    [server, releases] = await Promise.all([fetchServerUpdate(), fetchAutomatonReleases()]);
  }

  async function update(clientId: string): Promise<void> {
    sent = [...sent, clientId];
    refusals = { ...refusals, [clientId]: '' };
    const refusal = await startClientUpdate(clientId);
    if (refusal !== null) {
      refusals = { ...refusals, [clientId]: refusal };
    }
    await refreshAfterAction();
    sent = sent.filter((id) => id !== clientId);
  }

  async function dismiss(dismissed: UpdateLine[]): Promise<void> {
    const keys = dismissed.map(lineKey);
    dismissedHere = [...dismissedHere, ...keys];
    try {
      await dismissUpdates(dismissalsFor(dismissed));
    } catch (error) {
      dismissedHere = dismissedHere.filter((key) => !keys.includes(key));
      hidden = false;
      await showMessage("Couldn't dismiss the update", errorText(error));
    }
  }

  onMount(() => {
    void check();
    const timer = setInterval(() => void check(), CHECK_MS);
    return () => clearInterval(timer);
  });
</script>

{#if (lines.length > 0) && !hidden}
  <aside class="update-card" aria-label="Updates available" data-testid="update-card">
    <h3>{lines.length === 1 ? 'Update available' : 'Updates available'}</h3>
    {#each lines as line (line.id)}
      {@const clientId = line.onPC === undefined ? line.clientId : null}
      {@const working = line.downloading || ((clientId !== null) && sent.includes(clientId))}
      {@const error = (clientId !== null) && !working ? refusals[clientId] || line.error : ''}
      <div class="update-line" class:pc-update={clientId !== null}>
        <div class="update-text">
          <strong>{line.name}</strong>
          {#if line.onPC}<p>{line.onPC}</p>{/if}
          <p>{line.current} to <strong>{line.latest}</strong></p>
          {#if error}<p class="update-error" role="alert">{error}</p>{/if}
        </div>
        <div class="update-buttons">
          {#if clientId !== null}
            <button type="button" class="primary" disabled={working} onclick={() => void update(clientId)}>
              {working ? 'Updating...' : error ? 'Retry' : 'Update'}
            </button>
          {/if}
          <button type="button" aria-label="Dismiss {line.name}{line.onPC ? ' on ' + line.onPC : ''} {line.latest}"
            title="Hide this version on all devices until a new version is available" onclick={() => void dismiss([line])}>Dismiss</button>
        </div>
      </div>
    {/each}
    <div class="update-actions">
      {#if lines.length > 1}
        <button type="button" title="Hide all listed versions on all devices" onclick={() => void dismiss(lines)}>Dismiss all</button>
      {/if}
      <button type="button" onclick={() => (hidden = true)}>Hide until reload</button>
    </div>
  </aside>
{/if}
