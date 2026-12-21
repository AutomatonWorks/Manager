<script lang="ts">
  /* A tracked account's heading wherever the calendar splits by account: its name and in-game nickname. The one
     account of a game no HoYoLAB login allows yet has no name and gets no heading, and with no game on two accounts
     there is nothing to tell apart, so no heading either. */
  import { calendar } from '../../../lib/calendar/calendar.svelte';
  import type { TrackedAccount } from '../../../lib/calendar/calendarTypes';

  let { account }: { account: TrackedAccount } = $props();
</script>

{#if (account.name !== '') && (calendar.payload?.multiAccount === true)}
  <div class="cal-account-head" data-testid="cal-account-head">
    {account.name}
    {#if account.nickname !== ''}<span class="cal-account-nick">{account.nickname}</span>{/if}
  </div>
{/if}
