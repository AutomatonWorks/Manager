<script lang="ts">
  /* The page shell, laid out as Ultra's index.html. Ultra's grid areas, in order:
       "notes clients" / "events events" / "banners banners" from 980px up (one column below):
       #notesSection   Game notes (HoYoLAB)        left of the clients, 3fr : 2fr
       #eventsSection  Events & Reminders          full row under them
       #bannersSection Current Banners (gacha)     full row at the bottom
     On a phone <main> shows one view at a time, picked in the drawer (data-view, styles/phone.css). */
  import { onMount } from 'svelte';
  import AppHeader from './components/shell/AppHeader.svelte';
  import BannersSection from './components/calendar/banners/BannersSection.svelte';
  import CalendarSection from './components/calendar/agenda/CalendarSection.svelte';
  import ClientsSection from './components/clients/ClientsSection.svelte';
  import ConfirmDialog from './components/modal/ConfirmDialog.svelte';
  import InputDialog from './components/modal/InputDialog.svelte';
  import ModalScrim from './components/modal/ModalScrim.svelte';
  import PickDialog from './components/modal/PickDialog.svelte';
  import RunLogModal from './components/modal/RunLogModal.svelte';
  import RunReportModal from './components/modal/RunReportModal.svelte';
  import VideoPlayer from './components/video/VideoPlayer.svelte';
  import { runLog } from './lib/runs/log/runLog.svelte';
  import { reportClock } from './lib/runs/report/runReport';
  import { runReport } from './lib/runs/report/runReport.svelte';
  import { player } from './lib/video/player.svelte';
  import NotesSection from './components/notes/NotesSection.svelte';
  import LoginScreen from './components/shell/LoginScreen.svelte';
  import UpdateCard from './components/shell/UpdateCard.svelte';
  import TourGuide from './components/tour/TourGuide.svelte';
  import GachaResultPopup from './components/calendar/banners/GachaResultPopup.svelte';
  import LaunchDialog from './components/calendar/banners/LaunchDialog.svelte';
  import { gachaResult } from './lib/gacha/gachaExport.svelte';
  import { launchDialog } from './lib/gacha/gameLaunch.svelte';
  import { dialog, inputDialog, pickDialog } from './lib/dialogs/dialogs.svelte';
  import { clock, live, retryNow } from './lib/dashboard/live.svelte';
  import { closeTopmost } from './lib/dialogs/modalStack';
  import { restoreRowHeights } from './lib/dashboard/rowSize';
  import { bootSession, session } from './lib/session/session.svelte';
  import { installSheetSwipe, installTapTips, installViewportHeight } from './lib/mobile/touch';
  import { installDrawerSwipe } from './lib/mobile/drawerSwipe';
  import { installExternalLinks } from './lib/links/externalLinks';
  import { phoneNav } from './lib/mobile/phoneNav.svelte';
  import DesktopSiteBanner from './components/shell/DesktopSiteBanner.svelte';

  function onKeydown(event: KeyboardEvent): void {
    // Escape in fullscreen is the browser's own "leave fullscreen"
    if ((event.key !== 'Escape') || (document.fullscreenElement !== null)) {
      return;
    }
    if (closeTopmost()) {
      event.preventDefault();
    }
  }

  onMount(() => {
    restoreRowHeights();
    const teardowns = [bootSession(), installTapTips(), installViewportHeight(), installSheetSwipe(), installDrawerSwipe(), installExternalLinks()];
    return () => {
      for (const teardown of teardowns) {
        teardown();
      }
    };
  });

  // the body classes styles/shell.css keys on: booted (index.html stops waiting), stale (dimmed), refreshing. The login and
  // setup screens are booted too: no poll runs there, and index.html's watchdog would call the app hung.
  $effect(() => {
    const loggedOut = (session.view === 'login') || (session.view === 'setup');
    document.body.classList.toggle('booted', live.booted || loggedOut);
    document.body.classList.toggle('stale', live.booted && !live.reachable);
    document.body.classList.toggle('refreshing', live.refreshing);
  });
</script>

<svelte:document onkeydown={onKeydown} />

<!-- logged out, the dashboard (and any dialog open in it) goes entirely: nothing of it shows or polls -->
{#if (session.view === 'login') || (session.view === 'setup')}
  <LoginScreen setup={session.view === 'setup'} />
{:else}
  <AppHeader />

  <div id="staleBar">
    <div class="stale-text" role="status">
      {#if live.refreshing}
        <span>Refreshing...</span>
      {:else}
        <span class="stale-fault">Automaton Manager unreachable</span>
        <span>Retrying automatically</span>
        {#if live.lastGood > 0}
          <span>Last update {reportClock(live.lastGood / 1000, new Date(clock.now * 1000))}</span>
        {/if}
      {/if}
    </div>
    {#if !live.refreshing}
      <button disabled={live.retrying} onclick={retryNow}>{live.retrying ? 'Retrying...' : 'Retry now'}</button>
    {/if}
  </div>

  <main data-view={phoneNav.view}>
    <NotesSection />
    <ClientsSection />
    <CalendarSection />
    <BannersSection />
  </main>

  <TourGuide />

  <UpdateCard />

  {#if gachaResult.current !== null}
    {#key gachaResult.current}
      <GachaResultPopup result={gachaResult.current} />
    {/key}
  {/if}
  {#if launchDialog.current !== null}
    <LaunchDialog request={launchDialog.current} />
  {/if}

  {#if player.current !== null}
    {#key player.current}
      <VideoPlayer target={player.current} />
    {/key}
  {/if}
{/if}

<ModalScrim />
<DesktopSiteBanner />
{#if runLog.current !== null}
  {#key runLog.current}
    <RunLogModal target={runLog.current} />
  {/key}
{/if}
{#if runReport.clientId !== null}
  <RunReportModal clientId={runReport.clientId} />
{/if}
{#if pickDialog.current !== null}
  <PickDialog request={pickDialog.current} />
{/if}
{#if inputDialog.current !== null}
  {#key inputDialog.current}
    <InputDialog request={inputDialog.current} />
  {/key}
{/if}
{#if dialog.current !== null}
  <ConfirmDialog request={dialog.current} />
{/if}
