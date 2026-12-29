<script lang="ts">
  /* The row under the card's panes (Ultra's buildControlRow/updateControls): Start missing automaton (only while a game
     is open without its automaton), Stop, Close game, Watch, Log and Refresh. Watch opens the live player on whichever of the PC's games is in front. */
  import { errorText, refusalText, sendCommand, type ClientInfo } from '../../lib/api';
  import { closeGameTitle, liveGames, missingAutomatons } from '../../lib/clients/clientBadges';
  import { askPick, showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { refreshAfterAction } from '../../lib/dashboard/live.svelte';
  import { openLogModal } from '../../lib/runs/log/runLog.svelte';
  import { sendCmd } from '../../lib/runs/commands/runCommand';
  import { watchClient } from '../../lib/video/player.svelte';

  let { client }: { client: ClientInfo } = $props();

  let refreshing = $state(false);
  /** the PC whose run was told to stop: it can go on for minutes, until its fight ends */
  let stoppingOn = $state('');

  const host = $derived(client.name || client.clientId);
  const missing = $derived(missingAutomatons(client));
  const running = $derived(client.run?.state === 'running');
  const live = $derived(liveGames(client));
  const stopping = $derived(running && (stoppingOn === client.clientId));

  $effect(() => {
    if (!running) {
      stoppingOn = '';
    }
  });

  // asks which one when there are several
  async function startMissing(event: MouseEvent): Promise<void> {
    // focus inside the card freezes its updates, and this button is about to hide
    (event.currentTarget as HTMLButtonElement).blur();
    if (missing.length === 0) {
      return;
    }
    const name = missing.length === 1 ? missing[0] : await askPick('Start which automaton?', host, missing.map((value) => ({ value, label: value })));
    if (name !== null) {
      void sendCmd(client.clientId, 'start_automaton', { automaton: name });
    }
  }

  // same contract as the desktop STOP: the run halts at the step it is on, a macro is never cut in half
  async function stop(): Promise<void> {
    const { clientId } = client;
    if (await sendCmd(clientId, 'stop', {}, `Stop the run on ${host}?\nA fight already going finishes first.`, 'Stop')) {
      stoppingOn = clientId;
    }
  }

  async function closeGame(): Promise<void> {
    if (live.length === 0) {
      return;
    }
    let pick = live[0];
    let confirmMessage = '';
    if (live.length > 1) {
      // pressing a game's own button IS the confirmation: a second "are you sure" would be two dialogs for one click
      const options = live.map((game) => ({ value: game.name, label: game.state === 'stuck' ? `${game.label} (stuck)` : game.label }));
      const name = await askPick('Close which game?', host, options);
      const found = live.find((game) => game.name === name);
      if (found === undefined) {
        return;
      }
      pick = found;
    } else {
      confirmMessage = pick.state === 'stuck' ? `Kill ${pick.label}'s stuck process on ${host}?` : `Close ${pick.label} on ${host}?`;
    }
    void sendCmd(client.clientId, 'close_game', { automaton: pick.name }, confirmMessage, pick.state === 'stuck' ? 'Kill process' : 'Close game');
  }

  // The client re-reads its automatons' manifests, then the whole dashboard reloads. An offline client has nothing
  // to re-read; the reload still happens.
  async function refresh(): Promise<void> {
    refreshing = true;
    try {
      if (client.online) {
        const result = await sendCommand(client.clientId, 'refresh', {});
        if (!result.ok) {
          await showMessage('Refresh failed', refusalText(result));
        }
      }
    } catch (error) {
      await showMessage('Refresh failed', errorText(error));
    } finally {
      await refreshAfterAction();
      refreshing = false;
    }
  }
</script>

<div class="client-actions actions-row2">
  {#if missing.length > 0}
    <button title="Start {missing.join(', ')} beside its open game" onclick={startMissing}>Start missing automaton</button>
  {/if}
  <button class="danger" disabled={!client.online || !running || stopping} title="Stop after the current step finishes" onclick={() => void stop()}
    >{stopping ? 'Stopping...' : 'Stop'}</button
  >
  <button disabled={!client.online || (live.length === 0)} title={closeGameTitle(client.online, live)} onclick={closeGame}>Close game</button>
  <button disabled={!client.online || (client.automatons.length === 0)} onclick={() => void watchClient(client.clientId)}>Watch</button>
  <button disabled={!client.online} title="What this client's run has logged so far" onclick={() => openLogModal(client.clientId, host)}
    >Log</button
  >
  <button
    class="icon btn-refresh"
    class:busy={refreshing}
    disabled={refreshing}
    title="Refresh games, automatons and status now"
    aria-label="Refresh games, automatons and status now"
    onclick={refresh}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M20 11a8 8 0 1 0-2.3 5.7" /><path d="M20 4v7h-7" /></svg
    >
  </button>
</div>
