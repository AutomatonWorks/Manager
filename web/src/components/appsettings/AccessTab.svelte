<script lang="ts">
  /* Settings > Access (Ultra's Access tab). Login is always on, so there is no "remove"; changing the password and
     logging out act at once, not through the modal's Save. */
  import ChangePasswordModal from './ChangePasswordModal.svelte';
  import ForgotPassword from '../shell/ForgotPassword.svelte';
  import { onMount } from 'svelte';
  import { fetchAuthState } from '../../lib/authApi';
  import { logOut } from '../../lib/session.svelte';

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
  <div class="access-actions">
    <button onclick={() => void logOut()}>Log out</button>
    <button onclick={() => (changing = true)}>Change password</button>
  </div>
</div>
<p class="sub access-forgot">Forgot the password? <ForgotPassword /></p>

{#if changing}
  <ChangePasswordModal onclose={() => (changing = false)} />
{/if}

<style>
  .access-actions {
    display: flex;
    gap: 8px;
  }

  .access-forgot {
    margin-top: 10px;
  }
</style>
