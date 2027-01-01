<script lang="ts">
  /* The browser's "Desktop site" mode lays a phone out at a 980px viewport and ignores the viewport meta, so the
     page cannot undo it; this only says so. Detected on a touch screen with a desktop-wide layout that is shrunk
     to fit: wider than the screen, or shown zoomed out (with the viewport meta honoured the scale never drops
     below 1). The banner is zoomed by that same factor, so it reads at normal size. Dismiss lasts until the page
     reloads: while the mode stays on it is worth saying again. The installed app follows the browser's setting but
     has no browser menu, so there the way out goes through the browser. */
  import { onMount } from 'svelte';

  const DESKTOP_LAYOUT_PX = 900;
  const SHRUNK_FACTOR = 1.4;
  const installedApp = window.matchMedia('(display-mode: standalone)').matches;

  let zoom = $state(0);
  let dismissed = $state(false);

  function measure(): void {
    const touch = window.matchMedia('(pointer: coarse)').matches;
    const scale = window.visualViewport?.scale ?? 1;
    const shrink = Math.max(window.innerWidth / screen.width, 1 / scale);
    const desktopSite = touch && (window.innerWidth >= DESKTOP_LAYOUT_PX) && (shrink >= SHRUNK_FACTOR);
    zoom = desktopSite ? shrink : 0;
  }

  onMount(() => {
    measure();
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  });
</script>

{#if (zoom > 0) && !dismissed}
  <div class="desktop-site" role="alert" style:zoom data-testid="desktop-site-banner">
    <div class="desktop-site-head">
      <strong>Desktop site is on</strong>
      <button type="button" onclick={() => (dismissed = true)}>Dismiss</button>
    </div>
    {#if installedApp}
      <p>Open Manager in your browser. Turn off <strong>Desktop site</strong> in the browser menu, then reopen the app.</p>
    {:else}
      <p>To use the mobile layout, turn off <strong>Desktop site</strong> in your browser menu.</p>
    {/if}
  </div>
{/if}
