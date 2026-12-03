<script lang="ts">
  /* The Settings modal (Ultra's #settingsModal), opened from the header. Tabs edit a draft; Save sends it, Cancel
     drops it. Ultra's other tabs (General, Alert thresholds, Links, Access, Debug) join as their phases land. */
  import { onMount } from 'svelte';
  import GamesTab, { type GameDraft } from './GamesTab.svelte';
  import Modal from '../modal/Modal.svelte';
  import { errorText } from '../../lib/api';
  import { reloadCalendar } from '../../lib/calendar.svelte';
  import { fetchGames, setGameLayout } from '../../lib/calendarApi';
  import { toast } from '../../lib/dialogs.svelte';

  let { onclose }: { onclose: () => void } = $props();

  type Tab = 'games';
  const TABS: [Tab, string][] = [['games', 'Games']];

  let tab = $state<Tab>('games');
  let games = $state<GameDraft[] | null>(null);
  let error = $state('');
  let saving = $state(false);

  onMount(() => {
    fetchGames()
      .then((list) => {
        games = list.map((game) => ({ key: game.key, label: game.label, enabled: game.enabled }));
      })
      .catch((failure: unknown) => {
        error = `Couldn't load the games: ${errorText(failure)}`;
      });
  });

  async function save(): Promise<void> {
    if (games === null) {
      return;
    }
    saving = true;
    error = '';
    try {
      await setGameLayout(games.map((game) => ({ key: game.key, enabled: game.enabled })));
    } catch (failure) {
      error = `Failed: ${errorText(failure)}`;
      return;
    } finally {
      saving = false;
    }
    toast('settings saved');
    onclose();
    await reloadCalendar();
  }
</script>

<Modal id="settingsModal" titleId="settingsTitle" {onclose}>
  {#snippet head()}
    <h2 id="settingsTitle">Settings</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close settings" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="tabs settings-tabs" role="tablist">
    {#each TABS as [key, label] (key)}
      <button type="button" class="tab-btn" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}>{label}</button>
    {/each}
  </div>
  <div class="modal-body">
    {#if games === null}
      <div class="empty">{error || 'Loading...'}</div>
    {:else}
      <GamesTab bind:games />
      <p class="rem-error" role="alert">{error}</p>
    {/if}
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving || (games === null)} onclick={() => void save()}>Save</button>
  {/snippet}
</Modal>

<style>
  .settings-tabs {
    padding: 0 20px;
  }
</style>
