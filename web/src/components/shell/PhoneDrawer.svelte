<script lang="ts">
  /* The phone menu: slides in from the left (the header's burger, or a swipe from the left edge, lib/drawerSwipe.ts).
     The views first, then everything the phone header leaves out: the links strip, notifications, theme, Settings, Log out.
     Above the phone breakpoint it is never shown (styles/phone.css). */
  import HeaderLinks from '../links/HeaderLinks.svelte';
  import PushBell from './PushBell.svelte';
  import ThemeToggle from './ThemeToggle.svelte';
  import { reloadApp } from '../../lib/session/appReload';
  import { live } from '../../lib/dashboard/live.svelte';
  import { registerDialog } from '../../lib/dialogs/modalStack';
  import { headerLinks } from '../../lib/links/links.svelte';
  import { PHONE_VIEWS, phoneNav, setDrawerOpen, showView } from '../../lib/mobile/phoneNav.svelte';
  import { logOut } from '../../lib/session/session.svelte';
  import { openSettings } from '../../lib/settings/settingsLaunch.svelte';

  let { onaddlink }: { onaddlink: () => void } = $props();

  // under the tour (28) and every dialog (30 and up), over the page's own dropdowns (25, 26)
  const LAYER = 27;

  const close = (): void => setDrawerOpen(false);

  $effect(() => {
    if (phoneNav.drawerOpen) {
      return registerDialog(LAYER, close);
    }
    return undefined;
  });

  function settings(): void {
    close();
    openSettings();
  }

  function signOut(): void {
    close();
    void logOut();
  }

  function addLink(): void {
    close();
    onaddlink();
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div id="phoneDrawerScrim" class="phone-scrim" class:open={phoneNav.drawerOpen} onclick={close}></div>

<nav id="phoneDrawer" class="phone-drawer" class:open={phoneNav.drawerOpen} inert={!phoneNav.drawerOpen} aria-label="Menu" data-testid="phone-drawer">
  <div class="drawer-head">
    <span class="dot" class:on={live.reachable && live.booted}></span>
    <div>
      <div class="drawer-status">{live.booted ? (live.reachable ? 'Manager online' : 'Manager unreachable') : 'Connecting...'}</div>
      <div class="drawer-ver">v{live.version}</div>
    </div>
    <button class="icon quiet drawer-reload" title="Reload the app with the latest version" aria-label="Reload the app" onclick={() => void reloadApp()}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
        ><path d="M20 12a8 8 0 1 1-2.3-5.6" /><path d="M20 4v5h-5" /></svg
      >
    </button>
  </div>

  {#each PHONE_VIEWS as view (view.key)}
    <button class="drawer-row" class:current={phoneNav.view === view.key} aria-current={phoneNav.view === view.key ? 'page' : undefined} onclick={() => showView(view.key)}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        {#if view.key === 'overview'}
          <path d="M6 3h9l4 4v14H6z" /><path d="M9 12h6M9 16h6" />
        {:else if view.key === 'control'}
          <rect x="3" y="4" width="18" height="12" rx="1" /><path d="M8 20h8" />
        {:else}
          <path d="M5 3h14v18l-7-5-7 5z" />
        {/if}
      </svg>
      <span>{view.label}</span>
    </button>
  {/each}

  <div class="drawer-rule"></div>
  {#if headerLinks.links.length}
    <div class="drawer-section">Links</div>
    <div class="drawer-links"><HeaderLinks onadd={addLink} /></div>
  {:else}
    <button class="drawer-add-link" onclick={addLink}>+ Add a link</button>
  {/if}

  <div class="drawer-rule"></div>
  <PushBell label="Notifications" />
  <ThemeToggle label="Dark theme" />
  <button class="drawer-row" onclick={settings}>
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
      ><line x1="4" y1="7" x2="20" y2="7" /><circle cx="9.5" cy="7" r="2.1" /><line x1="4" y1="17" x2="20" y2="17" /><circle cx="14.5" cy="17" r="2.1" /></svg
    >
    <span>Settings</span>
  </button>
  <button class="drawer-row" onclick={signOut}>
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><polyline points="16 17 21 12 16 7" /><line x1="21" y1="12" x2="9" y2="12" /></svg
    >
    <span>Log out</span>
  </button>
</nav>
