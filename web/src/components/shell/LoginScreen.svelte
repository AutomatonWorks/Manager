<script lang="ts">
  /* Ultra's #loginScreen, in two modes: log in, or set the first password (a fresh manager has none, and whoever
     opens it first sets it, as in Ultra). */
  import { onMount } from 'svelte';
  import ForgotPassword from './ForgotPassword.svelte';
  import { ApiError } from '../../lib/api';
  import { login, MIN_PASSWORD_LENGTH, newPasswordProblem, setupPassword } from '../../lib/authApi';
  import { enter, session } from '../../lib/session.svelte';

  let { setup }: { setup: boolean } = $props();

  let password = $state('');
  let confirm = $state('');
  let error = $state('');
  let busy = $state(false);
  let helpOpen = $state(false);
  let passwordInput: HTMLInputElement;

  onMount(() => {
    const timer = setTimeout(() => passwordInput.focus(), 50);
    return () => clearTimeout(timer);
  });

  function failureText(failure: unknown): string {
    if (!(failure instanceof ApiError)) {
      return 'Cannot reach the manager.';
    }
    if (failure.status === 401) {
      return 'Wrong password.';
    }
    return failure.message;
  }

  async function submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    error = setup ? newPasswordProblem(password, confirm) : '';
    if (error) {
      return;
    }
    busy = true;
    try {
      if (setup) {
        await setupPassword(password);
      } else {
        await login(password);
      }
    } catch (failure) {
      if (setup && (failure instanceof ApiError) && (failure.status === 409)) {
        session.view = 'login';
        error = 'A password was just set from somewhere else: log in with it.';
      } else {
        error = failureText(failure);
      }
      return;
    } finally {
      busy = false;
    }
    password = '';
    confirm = '';
    enter();
  }
</script>

<div id="loginScreen">
  <div class="login-card">
    <img src="/icon-192.png" alt="Automaton Manager logo" />
    <h1>Automaton Manager</h1>
    {#if setup}
      <p class="login-intro">
        Set a password for this dashboard. At least {MIN_PASSWORD_LENGTH} characters; everyone who opens it will need it.
      </p>
    {/if}
    <form method="post" action="" onsubmit={(event) => void submit(event)}>
      <input type="text" name="username" autocomplete="username" value="admin" hidden />
      <input
        type="password"
        name="password"
        autocomplete={setup ? 'new-password' : 'current-password'}
        placeholder={setup ? 'New password' : 'Password'}
        aria-label={setup ? 'New password' : 'Password'}
        required
        bind:this={passwordInput}
        bind:value={password}
      />
      {#if setup}
        <input
          type="password"
          name="confirm"
          autocomplete="new-password"
          placeholder="Confirm password"
          aria-label="Confirm password"
          required
          bind:value={confirm}
        />
      {/if}
      <p class="login-error" role="alert">{error}</p>
      <button class="primary" type="submit" disabled={busy}>{setup ? 'Set password' : 'Unlock'}</button>
    </form>
    {#if !setup}
      <button class="login-forgot" type="button" onclick={() => (helpOpen = !helpOpen)}>Forgot password?</button>
      {#if helpOpen}
        <div class="login-help"><ForgotPassword /></div>
      {/if}
    {/if}
  </div>
</div>
