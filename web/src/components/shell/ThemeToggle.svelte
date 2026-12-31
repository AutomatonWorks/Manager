<script lang="ts">
  /* The light / dark toggle of Ultra's header, also on the login screen. The new theme spreads from its icon. */
  import { wipeTheme } from '../../lib/motion/themeWipe';
  import { currentTheme, toggleTheme, type Theme } from '../../lib/theme';

  /** label given: the phone drawer's row form, with a switch for "dark" */
  let { extraClass = '', label = '' }: { extraClass?: string; label?: string } = $props();

  let theme = $state<Theme>(currentTheme());

  function toggle(event: MouseEvent): void {
    const button = event.currentTarget as HTMLButtonElement;
    wipeTheme(button.querySelector('svg') ?? button, () => (theme = toggleTheme()));
  }
</script>

<button
  class="{label ? 'drawer-row' : 'icon quiet'} {extraClass}"
  type="button"
  title={label ? undefined : 'Toggle light / dark'}
  aria-label={label || 'Toggle light / dark'}
  role={label ? 'switch' : undefined}
  aria-checked={label ? (theme === 'dark') : undefined}
  onclick={toggle}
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
  {#if label}
    <span>{label}</span>
    <span class="switch" class:on={theme === 'dark'} aria-hidden="true"><span class="track"></span></span>
  {/if}
</button>
