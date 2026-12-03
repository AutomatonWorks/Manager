<script lang="ts">
  import { onMount } from 'svelte';
  import { fetchClients, type ClientInfo } from '../lib/api';
  import { age, clockTime } from '../lib/format';

  const POLL_MS = 5000;

  let clients = $state<ClientInfo[]>([]);
  let loaded = $state(false);
  let error = $state('');
  let openId = $state('');
  let now = $state(Date.now() / 1000);

  async function refresh(): Promise<void> {
    try {
      clients = await fetchClients();
      error = '';
    } catch (failure) {
      error = failure instanceof Error ? failure.message : String(failure);
    }
    loaded = true;
    now = Date.now() / 1000;
  }

  function toggle(clientId: string): void {
    openId = openId === clientId ? '' : clientId;
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), POLL_MS);
    return () => clearInterval(timer);
  });
</script>

<section aria-labelledby="clients-title">
  <h2 id="clients-title">Clients</h2>
  {#if error !== ''}
    <p class="error" role="alert">Could not load the clients: {error}</p>
  {/if}
  {#if loaded && clients.length === 0}
    <p class="empty">No client connected.</p>
  {/if}
  <ul>
    {#each clients as client (client.clientId)}
      <li>
        <button type="button" aria-expanded={openId === client.clientId} onclick={() => toggle(client.clientId)}>
          {client.name}
        </button>
        {#if openId === client.clientId}
          <dl data-testid="client-details">
            <dt>Version</dt>
            <dd>{client.version}</dd>
            <dt>Connected at</dt>
            <dd>{clockTime(client.connectedAt)}</dd>
            <dt>Last seen</dt>
            <dd>{age(client.lastSeen, now)}</dd>
          </dl>
        {/if}
      </li>
    {/each}
  </ul>
</section>

<style>
  h2 {
    margin: 0 0 0.5rem;
    font-size: 1rem;
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
  }

  ul:empty {
    display: none;
  }

  li + li {
    border-top: 1px solid var(--border);
  }

  button {
    width: 100%;
    padding: 0.6rem 0.75rem;
    border: 0;
    background: none;
    color: var(--text);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }

  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  dl {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 0.25rem 1rem;
    margin: 0;
    padding: 0 0.75rem 0.6rem;
    color: var(--muted);
  }

  dd {
    margin: 0;
    color: var(--text);
  }

  .empty {
    color: var(--muted);
  }

  .error {
    color: var(--danger);
  }
</style>
