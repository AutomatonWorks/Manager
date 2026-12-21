<script lang="ts">
  /* Settings > Access (Ultra's Access tab). Login is always on, so there is no "remove"; changing the password acts
     at once, not through the modal's Save. Log out sits in the modal's footer. */
  import ChangePasswordModal from './ChangePasswordModal.svelte';
  import { onMount } from 'svelte';
  import { fetchAuthState } from '../../../lib/session/authApi';

  let changing = $state(false);
  let email = $state('');

  onMount(() => {
    void fetchAuthState().then((state) => {
      email = state.email ?? '';
    });
  });
</script>

<div class="settings-row">
  <div>
    <div>Dashboard password</div>
    <div class="desc" data-testid="access-email">Logged in as {email}.</div>
  </div>
  <button onclick={() => (changing = true)}>Change password</button>
</div>

{#if changing}
  <ChangePasswordModal onclose={() => (changing = false)} />
{/if}
