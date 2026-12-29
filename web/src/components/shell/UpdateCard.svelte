<script lang="ts">
  /* The "update available" card in the corner: the server's own image (when it runs in a container), every
     online PC whose Windows app has a newer release, and every automaton a PC has behind its latest release.
     An automaton's line stays until it is dismissed, by its own button or by "OK", and then never shows that version
     again. "OK" hides the other lines until the page is reloaded. */
  import { onMount } from 'svelte';
  import { errorText } from '../../lib/api';
  import { board } from '../../lib/dashboard/dashboardState.svelte';
  import { live, refreshAfterAction } from '../../lib/dashboard/live.svelte';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import {
    dismissUpdate, fetchAutomatonReleases, fetchServerUpdate, startClientUpdate, type AutomatonReleases,
    type ServerUpdate,
  } from '../../lib/updates/updateApi';
  import { updateLines, type UpdateLine } from '../../lib/updates/updates';

  const CHECK_MS = 30 * 60 * 1000;

  let server = $state<ServerUpdate | null>(null);
  let releases = $state<AutomatonReleases | null>(null);
  let hidden = $state(false);
  // PCs just told to update, until the next poll says how it is going; and what a PC answered when it refused
  let sent = $state<string[]>([]);
  let refusals = $state<Record<string, string>>({});
  // dismissed here, by line and text (it names the version): gone at once, whatever a poll already on its way still says
  let dismissedHere = $state<string[]>([]);

  const lines = $derived(updateLines(server, live.clients, releases, board.dismissedUpdates)
    .filter((line) => !dismissedHere.includes(lineKey(line))));

  // two PCs can share a name, and so a text
  function lineKey(line: UpdateLine): string {
    return `${line.id} ${line.text}`;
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
    const updates = dismissed.flatMap((line) => line.automatonUpdate ?? []);
    dismissedHere = [...dismissedHere, ...keys];
    try {
      await Promise.all(updates.map(dismissUpdate));
    } catch (error) {
      dismissedHere = dismissedHere.filter((key) => !keys.includes(key));
      hidden = false;
      await showMessage("Couldn't dismiss the update", errorText(error));
    }
  }

  function acknowledge(): void {
    hidden = lines.some((line) => line.automatonUpdate === null);
    void dismiss(lines.filter((line) => line.automatonUpdate !== null));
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
        {#if line.automatonUpdate !== null}
          <button type="button" class="icon quiet" aria-label="Dismiss {line.text}" title="Dismiss" onclick={() => void dismiss([line])}>&times;</button>
        {/if}
      </div>
    {/each}
    <div class="update-actions">
      <button type="button" onclick={acknowledge}>OK</button>
    </div>
  </aside>
{/if}
