<script lang="ts">
  /* The "update available" card in the corner: the server's own image (when it runs in a container), every
     online PC whose Windows app has a newer release, and every automaton a PC has behind its latest release.
     "OK" hides it until the page is reloaded. */
  import { onMount } from 'svelte';
  import { live, refreshAfterAction } from '../../lib/dashboard/live.svelte';
  import {
    fetchAutomatonReleases, fetchServerUpdate, startClientUpdate, type AutomatonReleases, type ServerUpdate,
  } from '../../lib/updates/updateApi';
  import { updateLines } from '../../lib/updates/updates';

  const CHECK_MS = 30 * 60 * 1000;

  let server = $state<ServerUpdate | null>(null);
  let releases = $state<AutomatonReleases | null>(null);
  let hidden = $state(false);
  // PCs just told to update, until the next poll says how it is going; and what a PC answered when it refused
  let sent = $state<string[]>([]);
  let refusals = $state<Record<string, string>>({});

  const lines = $derived(updateLines(server, live.clients, releases));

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
      <div class="update-line">
        <div class="update-text">
          <strong>{line.text}</strong>
          {#if line.body}
            <p>{line.body}</p>
          {/if}
          {#if (line.clientId !== null) && (refusals[line.clientId] || line.error)}
            <p class="update-error">{refusals[line.clientId] || line.error}</p>
          {/if}
        </div>
        {#if line.clientId !== null}
          {@const clientId = line.clientId}
          {@const working = line.downloading || sent.includes(clientId)}
          <button type="button" class="primary" disabled={working} onclick={() => void update(clientId)}>
            {working ? 'Updating...' : 'Update'}
          </button>
        {/if}
      </div>
    {/each}
    <div class="update-actions">
      <button type="button" onclick={() => (hidden = true)}>OK</button>
    </div>
  </aside>
{/if}
