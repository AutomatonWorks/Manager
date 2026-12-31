<script lang="ts">
  import { onMount } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import { errorText, request } from '../../lib/api';
  import { queueOf, setQueue, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';

  type Presets = Record<string, QueueStep[]>;
  type Action = 'Load' | 'Delete' | 'Replace';
  const TIMEOUT_MS = 10000;

  let { clientId, onclose }: { clientId: string; onclose: () => void } = $props();
  const path = $derived(`/api/clients/${encodeURIComponent(clientId)}/queue_presets`);
  const queue = $derived(queueOf(clientId));
  let presets = $state.raw<Presets | null>(null);
  let name = $state('');
  let busy = $state(false);
  let error = $state('');
  let pending = $state.raw<{ action: Action; key: string } | null>(null);
  const keys = $derived(Object.keys(presets ?? {}).sort((a, b) => a.localeCompare(b)));

  onMount(() => { void refresh(); });

  async function refresh(): Promise<void> {
    busy = true;
    error = '';
    try {
      presets = await request<Presets>(path, { signal: AbortSignal.timeout(TIMEOUT_MS) });
    } catch (failure) {
      error = errorText(failure);
    } finally {
      busy = false;
    }
  }

  async function edit(key: string, steps: QueueStep[] | null): Promise<void> {
    busy = true;
    error = '';
    try {
      const previous = keys.includes(key) ? presets?.[key] : null;
      presets = await request<Presets>(path, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: key, previous, steps }),
        signal: AbortSignal.timeout(TIMEOUT_MS),
      });
      if (steps !== null) {
        name = '';
      }
      pending = null;
    } catch (failure) {
      error = errorText(failure);
    } finally {
      busy = false;
    }
  }

  function save(): void {
    const key = name.trim();
    if (keys.includes(key)) {
      pending = { action: 'Replace', key };
    } else {
      void edit(key, queue);
    }
  }

  function load(key: string): void {
    if (presets !== null) {
      setQueue(clientId, structuredClone(presets[key]));
      onclose();
    }
  }

  function confirm(action: Action, key: string): void {
    if (action === 'Load') {
      load(key);
    } else {
      void edit(key, action === 'Delete' ? null : queue);
    }
  }

  function close(): void {
    if (!busy || (presets === null)) {
      onclose();
    }
  }
</script>

<Modal id="queuePresetsModal" titleId="queuePresetsTitle" onclose={close}>
  {#snippet head()}
    <h2 id="queuePresetsTitle">Queue presets</h2>
    <span class="spacer"></span>
    <button class="icon quiet" disabled={busy && (presets !== null)} aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if error}
      <p class="rem-error" role="alert">{error}</p>
    {/if}
    {#if presets === null}
      {#if busy}
        <span class="sub">Loading presets...</span>
      {:else}
        <button onclick={() => void refresh()}>Retry</button>
      {/if}
    {:else if pending}
      <p class="confirm-desc">
        {#if pending.action === 'Load'}
          Replace the current queue with "{pending.key}"?
        {:else if pending.action === 'Delete'}
          Delete the preset "{pending.key}"?
        {:else}
          Replace "{pending.key}" with the current queue?
        {/if}
      </p>
    {:else}
      {#if queue.length}
        <form onsubmit={(event) => { event.preventDefault(); save(); }}>
          <label for="presetName">Save current queue</label>
          <div class="save-row">
            <input id="presetName" type="text" placeholder="Preset name" maxlength="60" disabled={busy} bind:value={name} />
            <button type="submit" class="primary" disabled={busy || !name.trim()}>Save</button>
          </div>
        </form>
      {/if}
      {#if keys.length}
        {#each keys as key (key)}
          {@const count = presets[key].length}
          <div class="preset">
            <button class="load" disabled={busy} aria-label={`Load ${key}`}
              onclick={() => queue.length ? (pending = { action: 'Load', key }) : load(key)}>
              <span>{key}</span>
              <span class="sub">{count} {count === 1 ? 'step' : 'steps'}</span>
              <span>Load</span>
            </button>
            <button disabled={busy} aria-label={`Delete ${key}`} onclick={() => (pending = { action: 'Delete', key })}>Delete</button>
          </div>
        {/each}
      {:else if !queue.length}
        <span class="sub">No presets yet. Add steps with + Queue to save a preset.</span>
      {/if}
    {/if}
  </div>
  {#if pending}
    {@const { action, key } = pending}
    <div class="modal-foot">
      <button disabled={busy} onclick={() => { pending = null; error = ''; }}>Cancel</button>
      <button class={action === 'Delete' ? 'danger-solid' : 'primary'} disabled={busy || ((action === 'Replace') && !queue.length)}
        onclick={() => confirm(action, key)}>{action} {action === 'Load' ? 'queue' : 'preset'}</button>
    </div>
  {/if}
</Modal>

<style>
  .save-row, .preset, .load {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .save-row, .preset + .preset {
    margin-top: 8px;
  }

  form + .preset {
    margin-top: 16px;
  }

  input, .load {
    flex: 1;
    min-width: 0;
  }

  input[type='text'] {
    font-size: 16px;
  }

  .load > :first-child, .confirm-desc {
    overflow-wrap: anywhere;
    white-space: normal;
    text-align: left;
  }

  .load > :first-child {
    flex: 1;
    min-width: 0;
  }

  .load .sub {
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
</style>
