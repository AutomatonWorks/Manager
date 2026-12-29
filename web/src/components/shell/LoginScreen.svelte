<script lang="ts">
  /* Ultra's #loginScreen, in two modes: log in, or create the first user, email and password (a fresh manager has
     none, and whoever opens it first creates it, as in Ultra). The email is there for more users later. */
  import { onMount } from 'svelte';
  import ForgotPassword from './ForgotPassword.svelte';
  import ThemeToggle from './ThemeToggle.svelte';
  import { ApiError } from '../../lib/api';
  import { emailProblem, login, MIN_PASSWORD_LENGTH, newPasswordProblem, setupPassword } from '../../lib/session/authApi';
  import { shake } from '../../lib/motion/feedback';
  import { enter, session } from '../../lib/session/session.svelte';

  let { setup }: { setup: boolean } = $props();

  let email = $state('');
  let password = $state('');
  let confirm = $state('');
  let error = $state('');
  let busy = $state(false);
  let helpOpen = $state(false);
  /** the refused fields, until one of them is edited */
  let invalid = $state<'' | 'email' | 'password' | 'both'>('');
  let emailInput: HTMLInputElement | undefined = $state();
  let passwordInput: HTMLInputElement | undefined = $state();
  let confirmInput: HTMLInputElement | undefined = $state();

  onMount(() => {
    const timer = setTimeout(() => emailInput?.focus(), 50);
    return () => clearTimeout(timer);
  });

  function failureText(failure: unknown): string {
    if (!(failure instanceof ApiError)) {
      return 'Cannot reach the manager.';
    }
    if (failure.status === 401) {
      return 'Wrong email or password.';
    }
    return failure.message;
  }

  function refuse(fields: 'email' | 'password' | 'both'): void {
    invalid = fields;
    if (fields !== 'password') {
      shake(emailInput);
    }
    if (fields !== 'email') {
      shake(passwordInput, confirmInput);
    }
  }

  async function submit(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const badEmail = emailProblem(email);
    error = badEmail || (setup ? newPasswordProblem(password, confirm) : '');
    if (error) {
      refuse(badEmail ? 'email' : 'password');
      return;
    }
    busy = true;
    try {
      if (setup) {
        await setupPassword(email, password);
      } else {
        await login(email, password);
      }
    } catch (failure) {
      if (setup && (failure instanceof ApiError) && (failure.status === 409)) {
        session.view = 'login';
        error = 'A password was just set from somewhere else: log in with it.';
      } else {
        error = failureText(failure);
        if ((failure instanceof ApiError) && (failure.status === 401)) {
          refuse('both');
        }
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
  <ThemeToggle extraClass="login-theme" />
  <div class="login-card">
    <img src="/icon.svg" alt="Automaton Manager logo" />
    <h1>Automaton Manager</h1>
    {#if setup}
      <p class="login-intro">
        Create a password of at least {MIN_PASSWORD_LENGTH} characters
      </p>
    {/if}
    <form method="post" action="" onsubmit={(event) => void submit(event)} oninput={() => (invalid = '')}>
      <input
        type="email"
        name="email"
        autocomplete="username"
        placeholder="Email"
        aria-label="Email"
        required
        aria-invalid={(invalid === 'email') || (invalid === 'both')}
        bind:this={emailInput}
        bind:value={email}
      />
      <input
        type="password"
        name="password"
        autocomplete={setup ? 'new-password' : 'current-password'}
        placeholder={setup ? 'New password' : 'Password'}
        aria-label={setup ? 'New password' : 'Password'}
        required
        aria-invalid={(invalid === 'password') || (invalid === 'both')}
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
          aria-invalid={invalid === 'password'}
          bind:this={confirmInput}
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
