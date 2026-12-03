<script lang="ts">
  /* The Settings modal (Ultra's #settingsModal), opened from the header, with Ultra's six tabs. Tabs edit a draft;
     Save sends every loaded tab, Cancel drops them. Tabs not ported yet show what they will hold. */
  import { onMount } from 'svelte';
  import GamesTab, { type GameDraft } from './GamesTab.svelte';
  import ThresholdsTab from './ThresholdsTab.svelte';
  import Modal from '../modal/Modal.svelte';
  import PendingFeature from '../shell/PendingFeature.svelte';
  import { errorText } from '../../lib/api';
  import { reloadCalendar } from '../../lib/calendar.svelte';
  import { fetchGames, setGameLayout } from '../../lib/calendarApi';
  import { toast } from '../../lib/dialogs.svelte';
  import { clampedTable, fetchThresholds, saveThresholds, type ThresholdData } from '../../lib/thresholdsApi';

  let { onclose }: { onclose: () => void } = $props();

  type Tab = 'general' | 'games' | 'thresholds' | 'links' | 'access' | 'debug';
  const TABS: [Tab, string][] = [
    ['general', 'General'],
    ['games', 'Games'],
    ['thresholds', 'Alert thresholds'],
    ['links', 'Links'],
    ['access', 'Access'],
    ['debug', 'Debug'],
  ];
  // the tabs not ported yet, and where they land
  const PENDING: Partial<Record<Tab, [string, string]>> = {
    general: ['Refresh intervals, the video pipeline and backups', 'being ported'],
    links: ['Header links', 'being ported'],
    access: ['The dashboard password', 'phase 4'],
    debug: ['Debug exports', 'being ported'],
  };

  let tab = $state<Tab>('general');
  let games = $state<GameDraft[] | null>(null);
  let thresholds = $state<ThresholdData | null>(null);
  let error = $state('');
  let saving = $state(false);

  onMount(() => {
    Promise.all([fetchGames(), fetchThresholds()])
      .then(([list, table]) => {
        games = list.map((game) => ({ key: game.key, label: game.label, enabled: game.enabled }));
        thresholds = table;
      })
      .catch((failure: unknown) => {
        error = `Couldn't load the settings: ${errorText(failure)}`;
      });
  });

  async function save(): Promise<void> {
    if ((games === null) || (thresholds === null)) {
      return;
    }
    saving = true;
    error = '';
    try {
      await setGameLayout(games.map((game) => ({ key: game.key, enabled: game.enabled })));
      await saveThresholds(clampedTable($state.snapshot(thresholds.thresholds)));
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
    {#if (games === null) || (thresholds === null)}
      <div class="empty">{error || 'Loading...'}</div>
    {:else if tab === 'games'}
      <GamesTab bind:games />
    {:else if tab === 'thresholds'}
      <ThresholdsTab bind:data={thresholds} />
    {:else}
      {@const [what, phase] = PENDING[tab] ?? ['This tab', 'being ported']}
      <PendingFeature {what} {phase} />
    {/if}
    {#if (games !== null) && (thresholds !== null)}
      <p class="rem-error" role="alert">{error}</p>
    {/if}
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving || (games === null) || (thresholds === null)} onclick={() => void save()}>Save</button>
  {/snippet}
</Modal>
