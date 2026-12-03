<script lang="ts">
  /* Ultra's header: brand + version, the manager status, the custom links strip, and the action icons on the right,
     in Ultra's order: the push-notifications bell, the theme toggle, the busy spinner, Settings. The modals sit
     outside <header>: its backdrop-filter would pin a fixed child to it. */
  import SettingsModal from '../appsettings/SettingsModal.svelte';
  import HeaderLinks from '../links/HeaderLinks.svelte';
  import LinkEditorModal from '../links/LinkEditorModal.svelte';
  import PushBell from './PushBell.svelte';
  import { errorText } from '../../lib/api';
  import { showMessage, toast } from '../../lib/dialogs.svelte';
  import { headerLinks, reloadLinks } from '../../lib/links.svelte';
  import { createLink, type LinkFields } from '../../lib/linksApi';
  import { live } from '../../lib/live.svelte';
  import { currentTheme, toggleTheme, type Theme } from '../../lib/theme';

  let theme = $state<Theme>(currentTheme());
  let settingsOpen = $state(false);
  let addingLink = $state(false);

  // the "+" tile has no Save of its own to wait for, so it writes through
  async function addLink(fields: LinkFields): Promise<boolean> {
    try {
      await createLink(fields);
    } catch (failure) {
      await showMessage('Add failed', errorText(failure));
      return false;
    }
    toast('link added');
    await reloadLinks();
    return true;
  }
</script>

<header>
  <div class="header-inner">
    <div class="brand">
      <img src="/icon-192.png" alt="" />
      <h1>Automaton Manager</h1>
      <span class="ver" data-testid="version">v{live.version}</span>
    </div>
    <span class="status-pill">
      <span class="dot" class:on={live.reachable && live.booted}></span>
      <span>{live.booted ? (live.reachable ? 'manager online' : 'manager unreachable') : 'connecting...'}</span>
    </span>
    <HeaderLinks onadd={() => (addingLink = true)} />
    <div class="hdr-actions">
      <PushBell />
      <button
        class="icon quiet"
        title="Toggle light / dark"
        aria-label="Toggle light / dark"
        onclick={() => (theme = toggleTheme())}
      >
        {#if theme === 'light'}
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
            ><circle cx="12" cy="12" r="4.2" /><path
              d="M12 2.5v2.4M12 19.1v2.4M4.3 4.3l1.7 1.7M18 18l1.7 1.7M2.5 12h2.4M19.1 12h2.4M4.3 19.7 6 18M18 6l1.7-1.7"
            /></svg
          >
        {:else}
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
            ><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z" /></svg
          >
        {/if}
      </button>
      <span class="spinner hdr-busy" class:show={live.busy} role="status" aria-label="Refreshing" title="Refreshing..."></span>
      <button class="icon quiet" title="Settings" aria-label="Settings" onclick={() => (settingsOpen = true)}>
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

{#if settingsOpen}
  <SettingsModal onclose={() => (settingsOpen = false)} />
{/if}
{#if addingLink}
  <LinkEditorModal link={null} types={headerLinks.types} defaultType={headerLinks.defaultType} onsave={addLink} onclose={() => (addingLink = false)} />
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
