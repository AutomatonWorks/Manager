<script lang="ts">
  /* "Game not running": OK, or Launch on the account picked beside it. The picker is a native select, since the
     custom dropdown's list would be cut off by the dialog. */
  import { onMount } from 'svelte';
  import Modal from '../../modal/Modal.svelte';
  import { errorText } from '../../../lib/api';
  import { knownAccounts } from '../../../lib/clients/accountLists.svelte';
  import { cachedAccounts } from '../../../lib/clients/automatonCache';
  import { LAUNCH_TITLE, launchDefault, launchDialog, launchGame, takesAccount, type LaunchRequest } from '../../../lib/gacha/gameLaunch.svelte';

  let { request }: { request: LaunchRequest } = $props();

  let picked = $state<string | null>(null);
  let error = $state('');
  const switches = $derived(takesAccount(request.launcher));
  const list = $derived(switches ? knownAccounts(request.clientId, request.launcher.id) : undefined);
  const accounts = $derived(list?.accounts ?? []);
  const several = $derived(accounts.length > 1);
  const selected = $derived(picked ?? ((list === undefined) ? '' : launchDefault(list, request.game)));
  // the accounts are read when the dashboard opens: neither shows unless that read is still going or failed
  const failure = $derived((list === undefined) ? error : '');
  const loading = $derived(switches && (list === undefined) && (error === ''));

  onMount(() => {
    if (switches) {
      cachedAccounts(request.clientId, request.launcher.id).catch((reason: unknown) => {
        error = errorText(reason);
      });
    }
  });

  function close(): void {
    launchDialog.current = null;
  }

  function launch(): void {
    const target = request;
    const account = several ? selected : undefined;
    close();
    void launchGame(target, account);
  }
</script>

<Modal id="launchModal" titleId="launchTitle" layer={60} onclose={close}>
  {#snippet head()}
    <h2 id="launchTitle">{LAUNCH_TITLE}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <p class="confirm-desc">{request.message}</p>
    {#if failure !== ''}
      <p class="launch-failure" role="alert">Couldn't read the accounts: {failure}</p>
    {/if}
    <div class="confirm-buttons">
      {#if loading}
        <select aria-label="Account" disabled><option>Loading accounts...</option></select>
      {:else if several}
        <select aria-label="Account" value={selected} onchange={(event) => (picked = event.currentTarget.value)}>
          {#each accounts as account (account.id)}
            <option value={account.id}>{account.name}{account.canLogin === false ? ' (check login or UID)' : ''}</option>
          {/each}
        </select>
      {/if}
      <button class="primary" disabled={loading || (failure !== '')} onclick={launch}>Launch</button>
      <button class="primary" data-autofocus onclick={close}>OK</button>
    </div>
  </div>
</Modal>

<style>
  select {
    flex: 1 1 0;
    min-width: 0;
  }

  .launch-failure {
    margin: 8px 0 0;
    color: var(--urgent);
    font-size: 13px;
    overflow-wrap: anywhere;
  }
</style>
