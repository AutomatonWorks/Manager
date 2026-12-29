<script lang="ts">
  /* Completed and Upcoming: one tab per account in scope, only when the game has more than one. */
  import { slidingTabs } from '../../../lib/motion/slidingTabs';
  import type { TrackedAccount } from '../../../lib/calendar/calendarTypes';

  let { accounts, selected = $bindable() }: { accounts: TrackedAccount[]; selected: string } = $props();
</script>

{#if accounts.length > 1}
  <div class="tabs account-tabs" role="tablist" aria-label="Accounts" {@attach slidingTabs}>
    {#each accounts as account (account.id)}
      <button
        type="button"
        class="tab-btn"
        class:active={selected === account.id}
        role="tab"
        aria-selected={selected === account.id}
        title={account.nickname || undefined}
        onclick={() => (selected = account.id)}>{account.name}</button
      >
    {/each}
  </div>
{/if}
