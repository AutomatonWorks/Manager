<script lang="ts">
  /* Ultra's header: brand + version, the manager status, the custom links strip, and the action icons on the right,
     the busy spinner first so its empty slot leaves no gap between them: the push-notifications bell, the theme
     toggle, then Settings (Log out is in its footer). On a phone the header is the burger, the brand and the current
     view, and the rest moves into PhoneDrawer. The modals sit outside <header>: its backdrop-filter would pin a
     fixed child to it. */
  import { MediaQuery } from 'svelte/reactivity';
  import SettingsModal from '../appsettings/SettingsModal.svelte';
  import HeaderLinks from '../links/HeaderLinks.svelte';
  import LinkEditorModal from '../links/LinkEditorModal.svelte';
  import PhoneDrawer from './PhoneDrawer.svelte';
  import PushBell from './PushBell.svelte';
  import ThemeToggle from './ThemeToggle.svelte';
  import { addLinkNow, headerLinks } from '../../lib/links/links.svelte';
  import { live } from '../../lib/dashboard/live.svelte';
  import { PHONE, phoneNav, setDrawerOpen, viewLabel } from '../../lib/mobile/phoneNav.svelte';
  import { closeSettings, openSettings, settingsLaunch } from '../../lib/settings/settingsLaunch.svelte';

  const phone = new MediaQuery(PHONE);

  let addingLink = $state(false);
</script>

<header>
  <div class="header-inner">
    <button class="icon quiet hdr-burger" title="Menu" aria-label="Menu" aria-expanded={phoneNav.drawerOpen} onclick={() => setDrawerOpen(true)}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16" /></svg>
    </button>
    <div class="brand">
      <img src="/icon.svg" alt="" />
      <h1>Automaton Manager</h1>
      <span class="ver" data-testid="version">v{live.version}</span>
      <span class="hdr-view">{viewLabel(phoneNav.view)}</span>
    </div>
    <span class="status-pill">
      <span class="dot" class:on={live.reachable && live.booted}></span>
      <span>{live.booted ? (live.reachable ? 'Manager online' : 'Manager unreachable') : 'Connecting...'}</span>
    </span>
    <HeaderLinks generalOnly onadd={() => (addingLink = true)} />
    <div class="hdr-actions">
      <span class="spinner hdr-busy" class:show={live.busy} role="status" aria-label="Refreshing" title="Refreshing..."></span>
      <PushBell />
      <ThemeToggle />
      <button class="icon quiet" title="Settings" aria-label="Settings" onclick={() => openSettings()}>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
          ><line x1="4" y1="7" x2="20" y2="7" /><circle cx="9.5" cy="7" r="2.1" /><line x1="4" y1="17" x2="20" y2="17" /><circle
            cx="14.5"
            cy="17"
            r="2.1"
          /></svg
        >
      </button>
    </div>
  </div>
</header>

<!-- only at phone width: above it the header itself holds all of this -->
{#if phone.current}
  <PhoneDrawer onaddlink={() => (addingLink = true)} />
{/if}

{#if settingsLaunch.open}
  <SettingsModal tab={settingsLaunch.tab} rule={settingsLaunch.rule} onclose={closeSettings} />
{/if}
{#if addingLink}
  <LinkEditorModal link={null} types={headerLinks.types} defaultType={headerLinks.defaultType} onsave={addLinkNow} onclose={() => (addingLink = false)} />
{/if}

<style>
  /* The slot is always present and only its visibility toggles, so appearing never shifts the icons. */
  .hdr-busy {
    width: 15px;
    height: 15px;
    border-width: 2px;
    visibility: hidden;
  }

  .hdr-busy.show {
    visibility: visible;
  }
</style>
