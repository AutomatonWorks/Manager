<script lang="ts">
  /* The page shell, laid out as Ultra's index.html. Ultra's grid areas, in order, and what fills them later:
       "notes clients" / "events events" / "banners banners" from 980px up (one column below):
       #notesSection   Game notes (HoYoLAB)        left of the clients, 3fr : 2fr
       #eventsSection  Events & Reminders          full row under them
       #bannersSection Current Banners (gacha)     full row at the bottom
     Only #clientsSection exists for now; styles/shell.css has the one-area grid. */
  import { onMount } from 'svelte';
  import AppHeader from './components/shell/AppHeader.svelte';
  import ClientsSection from './components/clients/ClientsSection.svelte';
  import ConfirmDialog from './components/modal/ConfirmDialog.svelte';
  import Toast from './components/modal/Toast.svelte';
  import { dialog } from './lib/dialogs.svelte';
  import { live, startLive } from './lib/live.svelte';
  import { closeTopmost } from './lib/modalStack';
  import { installSheetSwipe, installTapTips, installViewportHeight } from './lib/touch';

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
    const teardowns = [startLive(), installTapTips(), installViewportHeight(), installSheetSwipe()];
    return () => {
      for (const teardown of teardowns) {
        teardown();
      }
    };
  });

  // the body classes styles/shell.css keys on: booted (the loader goes), stale (dimmed), refreshing
  $effect(() => {
    document.body.classList.toggle('booted', live.booted);
    document.body.classList.toggle('stale', live.booted && !live.reachable);
    document.body.classList.toggle('refreshing', live.refreshing);
  });
</script>

<svelte:document onkeydown={onKeydown} />

<AppHeader />

<div id="staleBar" role="status">{live.refreshing ? 'Refreshing...' : 'Manager unreachable'}</div>

<div id="bootLoader"><span class="spinner" aria-hidden="true"></span><span>Loading the dashboard...</span></div>

<main>
  <ClientsSection />
</main>

<Toast />
{#if dialog.current !== null}
  <ConfirmDialog request={dialog.current} />
{/if}
