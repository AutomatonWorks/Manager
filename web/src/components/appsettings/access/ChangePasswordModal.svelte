<script lang="ts">
  /* Change the dashboard password (Ultra asked for it in a prompt). It writes at once, not through the Settings
     Save: the server ends every session, this one gets a fresh cookie and stays in. */
  import Modal from '../../modal/Modal.svelte';
  import { ApiError, errorText } from '../../../lib/api';
  import { shake } from '../../../lib/motion/feedback';
  import { changePassword, MIN_PASSWORD_LENGTH, newPasswordProblem } from '../../../lib/session/authApi';

  let { onclose }: { onclose: () => void } = $props();

  let current = $state('');
  let password = $state('');
  let confirm = $state('');
  let error = $state('');
  let saving = $state(false);
  let invalid = $state<HTMLInputElement | null>(null);
  let currentInput: HTMLInputElement;
  let newInput: HTMLInputElement;
  let confirmInput: HTMLInputElement;

  function showError(field: HTMLInputElement | null, message: string): void {
    invalid = field;
    error = message;
    field?.focus();
    shake(field);
  }

  function clearError(event: Event): void {
    if (!invalid || (event.target === invalid) || ((invalid === confirmInput) && (event.target === newInput))) {
      invalid = null;
      error = '';
    }
  }

  async function save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const problem = newPasswordProblem(password, confirm);
    if (problem) {
      showError((password.length < MIN_PASSWORD_LENGTH) ? newInput : confirmInput, problem);
      return;
    }
    saving = true;
    try {
      await changePassword(current, password);
    } catch (failure) {
      const wrong = (failure instanceof ApiError) && (failure.status === 401);
      showError(wrong ? currentInput : null, wrong ? 'The current password is wrong.' : errorText(failure));
      return;
    } finally {
      saving = false;
    }
    onclose();
  }
</script>

<Modal id="passwordModal" titleId="passwordModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="passwordModalTitle">Change password</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <form id="passwordForm" class="modal-body" onsubmit={(event) => void save(event)} oninput={clearError}>
    <input type="text" name="username" autocomplete="username" value="admin" hidden />
    <div class="field">
      <label for="passwordCurrent">Current password</label>
      <input type="password" id="passwordCurrent" autocomplete="current-password" bind:this={currentInput} bind:value={current}
        aria-invalid={invalid === currentInput} aria-describedby={invalid === currentInput ? 'passwordError' : undefined} />
      {#if invalid === currentInput}{@render problemText()}{/if}
    </div>
    <div class="field">
      <div class="new-label">
        <label for="passwordNew">New password</label>
        <small id="passwordMinimum">{MIN_PASSWORD_LENGTH}+ characters</small>
      </div>
      <input type="password" id="passwordNew" autocomplete="new-password" bind:this={newInput} bind:value={password}
        aria-invalid={invalid === newInput} aria-describedby={invalid === newInput ? 'passwordMinimum passwordError' : 'passwordMinimum'} />
      {#if invalid === newInput}{@render problemText()}{/if}
    </div>
    <div class="field">
      <label for="passwordConfirm">Confirm new password</label>
      <input type="password" id="passwordConfirm" autocomplete="new-password" bind:this={confirmInput} bind:value={confirm}
        aria-invalid={invalid === confirmInput} aria-describedby={invalid === confirmInput ? 'passwordError' : undefined} />
      {#if invalid === confirmInput}{@render problemText()}{/if}
    </div>
    <p class="sub">Other browsers will be signed out.</p>
    {#if !invalid && error}{@render problemText()}{/if}
  </form>
  {#snippet foot()}
    <button onclick={onclose}>Cancel</button>
    <button class="primary" type="submit" form="passwordForm" disabled={saving}>Change password</button>
  {/snippet}
</Modal>

{#snippet problemText()}
  <p class="rem-error" id="passwordError" role="alert">{error}</p>
{/snippet}

<style>
  label {
    font-size: 14px;
    font-weight: 600;
    color: var(--heading);
  }

  .new-label {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 4px;
  }

  small {
    font-size: 12px;
    color: var(--dim);
  }
</style>
