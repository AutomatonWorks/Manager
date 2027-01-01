<script lang="ts">
  /* A pull history export with the game closed: launches the game on the account picked, then stays open to retry the
     export. The picker is a native select, since the custom dropdown's list would be cut off by the dialog. */
  import { onMount } from 'svelte';
  import Modal from '../../modal/Modal.svelte';
  import { errorText } from '../../../lib/api';
  import { knownAccounts } from '../../../lib/clients/accountLists.svelte';
  import { cachedAccounts } from '../../../lib/clients/automatonCache';
  import {
    launchDefault, launchDialog, launchGame, reconnect, retryExport, takesAccount, type LaunchRequest,
  } from '../../../lib/gacha/gameLaunch.svelte';

  type Phase = LaunchRequest['phase'];

  const ACTION: Record<Phase, string> = {
    idle: 'Launch',
    launching: 'Launching...',
    ready: 'Retry export',
    exporting: 'Exporting...',
    missing: 'Retry export',
    offline: 'Reconnect',
    checking: 'Reconnect',
    timeout: 'Check again',
    closed: 'Launch again',
    failed: 'Retry export',
  };
  const BUSY: Phase[] = ['launching', 'exporting', 'checking'];
  const GUIDED: Phase[] = ['idle', 'launching', 'ready', 'exporting', 'missing', 'closed'];

  let { request }: { request: LaunchRequest } = $props();

  let picked = $state<string | null>(null);
  let error = $state('');
  let closeButton = $state<HTMLButtonElement>();
  const phase = $derived(request.phase);
  const launchable = $derived((phase === 'idle') || (phase === 'closed'));
  const status = $derived(statusText(phase));
  const switches = $derived(takesAccount(request.launcher));
  const list = $derived(switches ? knownAccounts(request.clientId, request.launcher.id) : undefined);
  const accounts = $derived(list?.accounts ?? []);
  const several = $derived(accounts.length > 1);
  const selected = $derived(picked ?? ((list === undefined) ? '' : launchDefault(list, request.game)));
  // the accounts are read when the dashboard opens: neither shows unless that read is still going or failed
  const failure = $derived((list === undefined) ? error : '');
  const loading = $derived(switches && (list === undefined) && (error === ''));
  const blocked = $derived(BUSY.includes(phase) || (launchable && (loading || (failure !== ''))));

  onMount(readAccounts);

  function readAccounts(): void {
    error = '';
    if (switches) {
      cachedAccounts(request.clientId, request.launcher.id).catch((reason: unknown) => {
        error = errorText(reason);
      });
    }
  }

  function statusText(current: Phase): string {
    switch (current) {
      case 'idle': return '';
      case 'launching': return 'Waiting for the game to open.';
      case 'ready': return 'The game is open.';
      case 'exporting': return `Exporting your ${request.history}.`;
      case 'missing': return `No ${request.history} found.`;
      case 'offline': return `${request.host} is offline.`;
      case 'checking': return `Checking ${request.host}.`;
      case 'timeout': return 'The game has not opened yet.';
      case 'closed': return 'The game is closed.';
      case 'failed': return 'The export failed.';
    }
  }

  function close(): void {
    launchDialog.current = null;
  }

  // the button pressed is about to be disabled or removed, which would drop the focus out of the dialog
  function keepFocus(): void {
    closeButton?.focus({ preventScroll: true });
  }

  function retryAccounts(): void {
    keepFocus();
    readAccounts();
  }

  function act(): void {
    keepFocus();
    if (launchable) {
      void launchGame(request, several ? selected : undefined);
    } else if ((phase === 'offline') || (phase === 'timeout')) {
      void reconnect(request);
    } else {
      void retryExport(request);
    }
  }
</script>

<Modal id="launchModal" titleId="launchTitle" layer={60} onclose={close}>
  {#snippet head()}
    <h2 id="launchTitle">{(phase === 'idle') ? `Launch ${request.label}?` : request.label}</h2>
    <span class="spacer"></span>
    <span class="sub host" title={request.host}>{request.host}</span>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div role="status">
      {#if status !== ''}
        <p class="status">{status}</p>
      {/if}
    </div>
    {#if (request.detail !== '') && (phase !== 'missing')}
      <p class="launch-failure" role="alert">{request.detail}</p>
    {/if}
    {#if GUIDED.includes(phase)}
      <ol>
        <li>
          {(phase === 'missing') ? 'Reopen' : 'Open'} your <strong>{request.history}</strong> in the game and wait for it to load.
        </li>
        <li>Return here and click <strong>Retry export</strong>.</li>
      </ol>
    {/if}
    {#if launchable}
      {#if failure !== ''}
        <div class="accounts-failure">
          <p class="launch-failure" role="alert">Couldn't read the accounts: {failure}</p>
          <button onclick={retryAccounts}>Retry</button>
        </div>
      {:else if loading}
        <label class="account">
          <span>Account</span>
          <select disabled><option>Loading accounts...</option></select>
        </label>
      {:else if several}
        <label class="account">
          <span>Account</span>
          <select value={selected} onchange={(event) => (picked = event.currentTarget.value)}>
            {#each accounts as account (account.id)}
              <option value={account.id}>{account.name}{account.canLogin === false ? ' (check login or UID)' : ''}</option>
            {/each}
          </select>
        </label>
      {/if}
    {/if}
  </div>
  {#snippet foot()}
    <button data-autofocus bind:this={closeButton} onclick={close}>{(phase === 'idle') ? 'Cancel' : 'Close'}</button>
    <button class="primary" disabled={blocked} onclick={act}>{ACTION[phase]}</button>
  {/snippet}
</Modal>

<style>
  .host {
    max-width: 45%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .modal-body {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding-top: 4px;
  }

  /* cancels the gap without hiding it: a hidden live region would not announce its first message */
  [role='status']:empty {
    margin-bottom: -12px;
  }

  p {
    margin: 0;
  }

  .status,
  strong {
    color: var(--heading);
    font-weight: 600;
  }

  .status {
    overflow-wrap: anywhere;
  }

  ol {
    margin: 0;
    padding-left: 20px;
  }

  li + li {
    margin-top: 6px;
  }

  .account {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  select {
    flex: 1 1 0;
    min-width: 0;
  }

  .accounts-failure {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  .accounts-failure button {
    flex: none;
  }

  .launch-failure {
    min-width: 0;
    color: var(--urgent);
    font-size: 13px;
    overflow-wrap: anywhere;
    white-space: pre-line;
  }
</style>
