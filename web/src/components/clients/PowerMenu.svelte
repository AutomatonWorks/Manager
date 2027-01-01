<script lang="ts">
  /* The power button on an online card and its dropdown (the PC's name, then Sleep and Hibernate apart from Shut down
     and Restart, as many as that PC can do). Picking one only asks; lib/power.ts confirms, sends and watches. */
  import { type ClientInfo } from '../../lib/api';
  import { askPower } from '../../lib/controls/power';
  import { pop } from '../../lib/motion/transitions';
  import { powerGroupsOf, powerLabel, type PowerAction } from '../../lib/controls/powerText';

  let { client }: { client: ClientInfo } = $props();

  let open = $state(false);
  let anchorEl: HTMLSpanElement | undefined = $state();
  let menuEl: HTMLDivElement | undefined = $state();
  let buttonEl: HTMLButtonElement | undefined = $state();

  const name = $derived(client.name || client.clientId);
  const groups = $derived(powerGroupsOf(client));

  $effect(() => {
    if (groups.length === 0) {
      open = false;
    }
  });

  $effect(() => {
    if (open) {
      menuEl?.querySelector<HTMLButtonElement>('[role="menuitem"]')?.focus();
    }
  });

  function close(refocus: boolean): void {
    open = false;
    if (refocus) {
      buttonEl?.focus();
    }
  }

  function pick(action: PowerAction): void {
    close(false);
    // the focused item is about to leave the page, and focus inside the card freezes its updates
    buttonEl?.blur();
    void askPower(client, action);
  }

  function outside(event: PointerEvent): void {
    if (open && !anchorEl?.contains(event.target as Node)) {
      close(false);
    }
  }

  function keys(event: KeyboardEvent): void {
    if (!open) {
      return;
    }
    if (event.key === 'Escape') {
      event.preventDefault();
      close(true);
      return;
    }
    if ((event.key !== 'ArrowDown') && (event.key !== 'ArrowUp')) {
      return;
    }
    event.preventDefault();
    const items = [...(menuEl?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') ?? [])];
    const at = items.indexOf(document.activeElement as HTMLButtonElement);
    const step = (event.key === 'ArrowDown') ? 1 : -1;
    items[(at + step + items.length) % items.length]?.focus();
  }
</script>

<svelte:window onpointerdown={outside} onkeydown={keys} />

{#if groups.length > 0}
  <span class="power-anchor" bind:this={anchorEl}>
    <button
      class="icon power-btn"
      class:open
      bind:this={buttonEl}
      title="Power"
      aria-label="Power"
      aria-haspopup="menu"
      aria-expanded={open}
      onclick={() => (open = !open)}
    >
      {@render icon('shutdown')}
    </button>
    {#if open}
      <div class="power-menu" role="menu" aria-label="Power options for {name}" bind:this={menuEl} transition:pop>
        <div class="power-host" aria-hidden="true">{name}</div>
        {#each groups as group, index (group[0])}
          {#if index > 0}
            <div class="power-divider" role="separator"></div>
          {/if}
          {#each group as action (action)}
            <button type="button" class="power-item" class:danger={action === 'shutdown'} role="menuitem" onclick={() => pick(action)}>
              {@render icon(action)}{powerLabel(action)}
            </button>
          {/each}
        {/each}
      </div>
    {/if}
  </span>
{/if}

{#snippet icon(action: PowerAction)}
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    {#if action === 'sleep'}
      <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
    {:else if action === 'hibernate'}
      <path d="M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9s8 4 8 9" />
    {:else if action === 'restart'}
      <path d="M20 12a8 8 0 1 1-2.3-5.6" /><path d="M20 4v5h-5" />
    {:else}
      <path d="M12 3v8" /><path d="M6.4 6.6a8 8 0 1 0 11.2 0" />
    {/if}
  </svg>
{/snippet}
