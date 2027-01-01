<script lang="ts">
  /* The Settings modal (Ultra's #settingsModal), opened from the header, with Ultra's six tabs plus Sources (the
     calendar's source switches and filter rules). Tabs edit a draft; Save sends every loaded tab, Cancel drops
     them. Access and Debug act at once instead. "Hide events like this..." opens it on Sources with a rule. */
  import { onMount, tick, untrack } from 'svelte';
  import AccessTab from './access/AccessTab.svelte';
  import DebugTab from './DebugTab.svelte';
  import GamesTab, { type GameDraft } from './GamesTab.svelte';
  import GeneralTab, { type GeneralDraft } from './GeneralTab.svelte';
  import LinksTab from './LinksTab.svelte';
  import SourcesTab from './sources/SourcesTab.svelte';
  import ThresholdsTab from './ThresholdsTab.svelte';
  import LinkEditorModal from '../links/LinkEditorModal.svelte';
  import Modal from '../modal/Modal.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { errorText } from '../../lib/api';
  import { slidingTabs } from '../../lib/motion/slidingTabs';
  import { fetchPollHours, fetchSchedule, savePollHours, saveSchedule } from '../../lib/settings/backupsApi';
  import { reloadCalendar } from '../../lib/calendar/calendar.svelte';
  import { fetchGames, setGameLayout } from '../../lib/calendar/calendarApi';
  import { createRule, deleteRule, fetchRules, fetchSources, setSource, updateRule } from '../../lib/calendar/editing/calendarFiltersApi';
  import type { FilterRule, GameInfo, SourceReport } from '../../lib/calendar/calendarTypes';
  import { fetchPollMinutes, savePollMinutes } from '../../lib/notes/notesApi';
  import { fetchRunTimeouts, saveRunTimeouts } from '../../lib/runs/commands/runTimeoutsApi';
  import { logOut } from '../../lib/session/session.svelte';
  import { loadStyle, reloadLinks, revertStyle, saveStyle } from '../../lib/links/links.svelte';
  import { createLink, deleteLink, fetchLinks, orderLinks, updateLink, type IconSettings, type LinkFields } from '../../lib/links/linksApi';
  import { applyDraft, beginDraft, putLink, type DraftLink, type LinksDraft, type LinksWriter } from '../../lib/links/linksDraft';
  import type { SettingsTab } from '../../lib/settings/settingsLaunch.svelte';
  import { applySourcesDraft, beginSourcesDraft, type SourcesDraft, type SourcesWriter } from '../../lib/settings/sourcesDraft';
  import { editedThresholds, fetchThresholds, leadProblem, saveThresholds, type SharedEdits, type ThresholdData } from '../../lib/settings/thresholdsApi';

  interface Props {
    /** the tab it opens on */
    tab?: SettingsTab;
    /** a new filter rule for the Sources tab's editor to open on */
    rule?: FilterRule | null;
    onclose: () => void;
  }

  let { tab: startTab = 'general', rule = null, onclose }: Props = $props();

  // a failed load leaves the field blank and unsaved, so one dead route cannot stop the other settings opening
  function fetchNotesMinutes(): Promise<number | null> {
    return fetchPollMinutes().catch(() => null);
  }

  type Tab = SettingsTab;
  const TABS: [Tab, string][] = [
    ['general', 'General'],
    ['games', 'Games'],
    ['thresholds', 'Alert thresholds'],
    ['links', 'Links'],
    ['sources', 'Sources'],
    ['access', 'Access'],
    ['debug', 'Debug'],
  ];
  const LINKS_WRITER: LinksWriter = { remove: deleteLink, create: createLink, update: updateLink, order: orderLinks };
  const SOURCES_WRITER: SourcesWriter = { setSource, create: createRule, update: updateRule, remove: deleteRule };

  let tab = $state<Tab>(untrack(() => startTab));
  let pendingRule = $state<FilterRule | null>(untrack(() => rule));
  let sources = $state<SourcesDraft | null>(null);
  let sourceReport = $state<SourceReport>({});
  let gameList = $state<GameInfo[]>([]);
  let general = $state<GeneralDraft | null>(null);
  let games = $state<GameDraft[] | null>(null);
  let thresholds = $state<ThresholdData | null>(null);
  let shared = $state<SharedEdits>({ events: {}, banner: {} });
  let thresholdTab: ThresholdsTab | undefined = $state();
  let links = $state<LinksDraft | null>(null);
  let linkStyle = $state<IconSettings | null>(null);
  let linkTypes = $state<Record<string, string>>({});
  let defaultLinkType = $state('');
  // the link editor: undefined while closed, null while adding
  let editing = $state<DraftLink | null | undefined>(undefined);
  let error = $state('');
  let saving = $state(false);
  const ready = $derived((general !== null) && (games !== null) && (thresholds !== null) && (links !== null) && (linkStyle !== null)
    && (sources !== null));

  onMount(() => {
    Promise.all([fetchGames(), fetchThresholds(), fetchLinks(), loadStyle(), fetchPollHours(), fetchSchedule(), fetchNotesMinutes(),
      fetchSources(), fetchRules(), fetchRunTimeouts()])
      .then(([list, table, linkPayload, style, pollHours, schedule, notesMinutes, report, rules, timeouts]) => {
        sources = beginSourcesDraft(report, rules);
        sourceReport = report;
        gameList = list;
        general = {
          notesMinutes,
          pollHours,
          backupAuto: schedule.auto,
          backupIntervalHours: schedule.intervalHours,
          backupKeep: schedule.keep,
          launchMinutes: String(timeouts.launchMinutes),
          stallMinutes: String(timeouts.stallMinutes),
        };
        games = list.map((game) => ({ key: game.key, label: game.label, enabled: game.enabled }));
        thresholds = table;
        links = beginDraft(linkPayload.links);
        linkTypes = linkPayload.types;
        defaultLinkType = linkPayload.defaultType;
        linkStyle = style;
      })
      .catch((failure: unknown) => {
        error = `Couldn't load the settings: ${errorText(failure)}`;
      });
    // the size and restyle preview live on the header; leaving without Save puts the saved ones back
    return revertStyle;
  });

  async function save(): Promise<void> {
    if ((general === null) || (games === null) || (thresholds === null) || (links === null) || (linkStyle === null) || (sources === null)) {
      return;
    }
    if (leadProblem(shared.leadText)) {
      tab = 'thresholds';
      await tick();
      await thresholdTab?.focusLead();
      return;
    }
    saving = true;
    error = '';
    try {
      if (general.notesMinutes !== null) {
        await savePollMinutes(general.notesMinutes);
      }
      await savePollHours(general.pollHours);
      await saveRunTimeouts(general.launchMinutes, general.stallMinutes);
      await saveSchedule({ auto: general.backupAuto, intervalHours: general.backupIntervalHours, keep: general.backupKeep });
      await setGameLayout(games.map((game) => ({ key: game.key, enabled: game.enabled })));
      await saveThresholds(editedThresholds($state.snapshot(thresholds), $state.snapshot(shared)));
      await saveStyle($state.snapshot(linkStyle));
      await applyDraft(links, LINKS_WRITER);
      await applySourcesDraft(sources, SOURCES_WRITER);
    } catch (failure) {
      error = `Failed: ${errorText(failure)}`;
      return;
    } finally {
      saving = false;
    }
    onclose();
    await Promise.all([reloadCalendar(), reloadLinks()]);
  }

  async function stageLink(fields: LinkFields): Promise<boolean> {
    if (links !== null) {
      putLink(links, editing?.id ?? null, fields);
    }
    return true;
  }
</script>

<Modal id="settingsModal" titleId="settingsTitle" {onclose}>
  {#snippet head()}
    <h2 id="settingsTitle">Settings</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close settings" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="tabs settings-tabs" role="tablist" {@attach slidingTabs}>
    {#each TABS as [key, label] (key)}
      <button type="button" class="tab-btn" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}>{label}</button>
    {/each}
  </div>
  <div class="modal-body">
    {#if (general === null) || (games === null) || (thresholds === null) || (links === null) || (linkStyle === null) || (sources === null)}
      {#if error}
        <div class="empty">{error}</div>
      {:else}
        <SkeletonRows rows={8} />
      {/if}
    {:else if tab === 'general'}
      <GeneralTab bind:draft={general} />
    {:else if tab === 'games'}
      <GamesTab bind:games />
    {:else if tab === 'thresholds'}
      <ThresholdsTab bind:this={thresholdTab} bind:data={thresholds} bind:shared />
    {:else if tab === 'links'}
      <LinksTab bind:draft={links} bind:style={linkStyle} types={linkTypes} onedit={(link) => (editing = link)} />
    {:else if tab === 'sources'}
      <SourcesTab bind:draft={sources} report={sourceReport} games={gameList} startRule={pendingRule} onstarted={() => (pendingRule = null)} onreport={(report) => (sourceReport = report)} />
    {:else if tab === 'access'}
      <AccessTab />
    {:else}
      <DebugTab />
    {/if}
    {#if ready}
      <p class="rem-error" role="alert">{error}</p>
    {/if}
  </div>
  {#snippet foot()}
    <button class="foot-logout" onclick={() => void logOut()}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
        ><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><polyline points="16 17 21 12 16 7" /><line x1="21" y1="12" x2="9" y2="12" /></svg
      >
      <span>Log out</span>
    </button>
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving || !ready} onclick={() => void save()}>Save</button>
  {/snippet}
</Modal>

{#if editing !== undefined}
  <LinkEditorModal staged link={editing} types={linkTypes} defaultType={defaultLinkType} onsave={stageLink} onclose={() => (editing = undefined)} />
{/if}
