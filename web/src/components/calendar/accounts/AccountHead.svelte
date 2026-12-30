<script lang="ts">
  /* A tracked account's heading wherever the calendar splits by account: its name and distinct in-game nickname. */
  import type { TrackedAccount } from '../../../lib/calendar/calendarTypes';

  let { account }: { account: TrackedAccount } = $props();
</script>

{#if account.name !== ''}
  <div class="cal-account-head" data-testid="cal-account-head">
    {account.name}
    {#if account.nickname && (account.nickname.trim().toLowerCase() !== account.name.trim().toLowerCase())}
      <span class="cal-account-nick">{account.nickname}</span>
    {/if}
  </div>
{/if}
