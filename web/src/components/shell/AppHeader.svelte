<script lang="ts">
  /* Ultra's header: brand + version, the manager status, and the action icons on the right.
     Later phases slot in here, in Ultra's order: the custom links strip (.hdr-links) after the status, and in
     .hdr-actions the push-notifications bell before the theme toggle and the Settings button after the
     busy spinner. */
  import { live } from '../../lib/live.svelte';
  import { currentTheme, toggleTheme, type Theme } from '../../lib/theme';

  let theme = $state<Theme>(currentTheme());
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
    <div class="hdr-actions">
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
    </div>
  </div>
</header>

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
