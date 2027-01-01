<script lang="ts">
  /* The PC's avatar and name; with several PCs, the button that opens the list to switch between them. */
  import { tick } from 'svelte';
  import type { ClientInfo } from '../../lib/api';
  import { pickerStatus, unseenFailure } from '../../lib/clients/clientChoice';
  import { clientChoice, pickClient } from '../../lib/clients/clientChoice.svelte';
  import { clock, live } from '../../lib/dashboard/live.svelte';
  import { moveHighlight } from '../../lib/dialogs/dropdown';
  import { pop } from '../../lib/motion/transitions';

  let { client }: { client: ClientInfo } = $props();

  const uid = $props.id();
  let open = $state(false);
  let highlight = $state(0);
  let root: HTMLSpanElement | undefined = $state();
  let button: HTMLButtonElement | undefined = $state();
  let list: HTMLUListElement | undefined = $state();

  const name = $derived(nameOf(client));
  const failed = $derived(live.clients.filter((other) => (other.clientId !== client.clientId) && unseenFailure(other, clientChoice.seen)));
  const failedText = $derived(failed.length > 0 ? `Run failed on ${failed.map(nameOf).join(', ')}` : '');

  function nameOf(target: ClientInfo): string {
    return target.name || target.clientId;
  }

  async function show(): Promise<void> {
    highlight = Math.max(0, live.clients.findIndex((other) => other.clientId === client.clientId));
    open = true;
    await tick();
    list?.focus();
  }

  function hide(refocus: boolean): void {
    open = false;
    if (refocus) {
      button?.focus();
    }
  }

  function pick(index: number): void {
    const picked = live.clients[index];
    if (picked !== undefined) {
      pickClient(picked.clientId);
    }
    hide(true);
  }

  function onButtonKey(event: KeyboardEvent): void {
    if ((event.key === 'ArrowDown') || (event.key === 'ArrowUp')) {
      event.preventDefault();
      void show();
    }
  }

  function onListKey(event: KeyboardEvent): void {
    const next = moveHighlight(event.key, highlight, live.clients.length);
    if (next !== null) {
      event.preventDefault();
      highlight = next;
    } else if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      pick(highlight);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      hide(true);
    } else if (event.key === 'Tab') {
      hide(false);
    }
  }

  function onWindowDown(event: PointerEvent): void {
    if (open && !root?.contains(event.target as Node)) {
      hide(false);
    }
  }
</script>

<svelte:window onpointerdown={onWindowDown} />

{#snippet face()}
  <span class="avatar">{name[0]?.toUpperCase() ?? '?'}</span>
  <span class="hostname">{name}</span>
{/snippet}

<span class="client-picker" bind:this={root}>
  {#if live.clients.length > 1}
    <button
      type="button"
      class="client-name"
      class:failed={failedText !== ''}
      aria-haspopup="listbox"
      aria-expanded={open}
      aria-label={failedText ? `Client: ${name}. ${failedText}` : `Client: ${name}`}
      title={failedText || 'Switch client'}
      bind:this={button}
      onclick={() => (open ? hide(true) : void show())}
      onkeydown={onButtonKey}
    >
      {@render face()}
      {#if failed.length > 0}
        <span class="client-name-failed">
          <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5L22 20.5H2zM12 10v5M12 17v1.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" /></svg>
          {failed.length}
        </span>
      {/if}
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d={open ? 'M2 8l4-4 4 4' : 'M2 4l4 4 4-4'} fill="none" stroke="currentColor" stroke-width="1.8" /></svg>
    </button>
    {#if open}
      <ul
        class="client-menu"
        role="listbox"
        tabindex="-1"
        aria-label="Client"
        aria-activedescendant={`${uid}-opt-${highlight}`}
        bind:this={list}
        onkeydown={onListKey}
        transition:pop
      >
        {#each live.clients as other, index (other.clientId)}
          {@const status = pickerStatus(other, clock.now)}
          <li
            id={`${uid}-opt-${index}`}
            class="client-option"
            class:on={other.clientId === client.clientId}
            class:hover={index === highlight}
            role="option"
            aria-selected={other.clientId === client.clientId}
            onpointermove={() => (highlight = index)}
            onclick={() => pick(index)}
            onkeydown={onListKey}
          >
            {#if other.clientId === client.clientId}
              <svg class="client-option-tick" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7.5l3 3 7-7" fill="none" stroke="currentColor" stroke-width="2" /></svg>
            {/if}
            <span class="client-option-line">
              <span class="client-option-name" title={nameOf(other)}>{nameOf(other)}</span>
              <span class="client-option-state {status.cls}" title={status.text}>{status.text}</span>
            </span>
            {#if unseenFailure(other, clientChoice.seen)}
              <span class="client-option-failed">Run failed</span>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
  {:else}
    <span class="client-name">{@render face()}</span>
  {/if}
</span>
