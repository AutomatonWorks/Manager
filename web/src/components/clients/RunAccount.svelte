<script lang="ts">
  import { tick } from 'svelte';
  import { rememberAccounts } from '../../lib/clients/accountCounts.svelte';
  import { cachedAccounts } from '../../lib/clients/automatonCache';
  import type { Account } from '../../lib/settings/settingsSession';
  import type { RunAccount } from '../../lib/dashboard/dashboardState.svelte';

  interface Props {
    clientId: string;
    automaton: string;
    available: boolean;
    selected: RunAccount;
    /** a queue row: the name as text, a select only while it is edited */
    inRow?: boolean;
    onchange: (target: RunAccount) => void;
  }

  const CHOOSE = 'Choose account';

  let { clientId, automaton, available, selected, inRow = false, onchange }: Props = $props();
  let accounts = $state<Account[]>([]);
  let editing = $state(false);
  let picker = $state<HTMLSelectElement>();
  const shownName = $derived(accounts.find((item) => item.id === selected.account)?.name ?? selected.accountName ?? selected.account ?? CHOOSE);

  $effect(() => {
    accounts = [];
    if (!available || !automaton) {
      return;
    }
    let current = true;
    void cachedAccounts(clientId, automaton).then((result) => {
      if (current) {
        accounts = result.accounts;
        rememberAccounts(clientId, automaton, accounts.length);
      }
    }).catch(() => {
      // An offline client can still display a previously staged target.
    });
    return () => { current = false; };
  });

  function choose(id: string): void {
    const found = accounts.find((item) => item.id === id);
    editing = false;
    onchange(found ? { account: found.id, accountName: found.name } : {});
  }

  async function edit(): Promise<void> {
    editing = true;
    await tick();
    picker?.focus();
  }

  function editorKey(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      editing = false;
    }
  }
</script>

{#snippet options()}
  {#if !selected.account}
    <option value="" disabled>{CHOOSE}</option>
  {/if}
  {#if selected.account && !accounts.some((item) => item.id === selected.account)}
    <option value={selected.account} disabled>{selected.accountName ?? selected.account} (unavailable)</option>
  {/if}
  {#each accounts as item (item.id)}
    <option value={item.id}>{item.name}{item.canLogin === false ? ' (check login or UID)' : ''}</option>
  {/each}
{/snippet}

{#if (accounts.length > 1) || (selected.account !== undefined)}
  {#if !inRow}
    <label class="sel-field run-account">
      <span>Account</span>
      <select value={selected.account ?? ''} onchange={(event) => choose(event.currentTarget.value)}>
        {@render options()}
      </select>
    </label>
  {:else if editing}
    <select class="qs-sel" aria-label="Account" bind:this={picker} value={selected.account ?? ''}
      onchange={(event) => choose(event.currentTarget.value)} onblur={() => (editing = false)} onkeydown={editorKey}>
      {@render options()}
    </select>
  {:else}
    <button type="button" class="qs-account qs-edit" title="{shownName} (change the account)" onclick={() => void edit()}>
      <span class="qs-txt">{shownName}</span>
    </button>
  {/if}
{/if}

<style>
  .run-account { flex: 1 1 90px; }
</style>
