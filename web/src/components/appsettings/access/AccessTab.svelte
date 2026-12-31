<script lang="ts">
  /* Settings > Access (Ultra's Access tab). Login is always on, so there is no "remove"; changing the password acts
     at once, not through the modal's Save. Log out sits in the modal's footer. */
  import ChangePasswordModal from './ChangePasswordModal.svelte';
  import { onMount } from 'svelte';
  import { fetchAuthState } from '../../../lib/session/authApi';

  let changing = $state(false);
  let email = $state<string | null | undefined>();

  onMount(() => {
    void fetchAuthState()
      .then((state) => { email = state.email; })
      .catch(() => { email = null; });
  });
</script>

<div class="settings-row">
  <div>
    <h3>Signed in as</h3>
    <div class="desc email" data-testid="access-email">{email === undefined ? 'Loading...' : email ?? 'Email unavailable'}</div>
  </div>
  <button onclick={() => (changing = true)}>Change password</button>
</div>

{#if changing}
  <ChangePasswordModal onclose={() => (changing = false)} />
{/if}

<style>
  h3 {
    margin: 0;
  }

  .settings-row .email {
    font-size: 14px;
    color: var(--fg);
    overflow-wrap: anywhere;
  }
</style>
