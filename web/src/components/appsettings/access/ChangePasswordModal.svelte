<script lang="ts">
  /* Change the dashboard password (Ultra asked for it in a prompt). It writes at once, not through the Settings
     Save: the server ends every session, this one gets a fresh cookie and stays in. */
  import Modal from '../../modal/Modal.svelte';
  import { ApiError, errorText } from '../../../lib/api';
  import { shake } from '../../../lib/motion/feedback';
  import { changePassword, newPasswordProblem } from '../../../lib/session/authApi';
  import { toast } from '../../../lib/dialogs/dialogs.svelte';

  let { onclose }: { onclose: () => void } = $props();

  let current = $state('');
  let password = $state('');
  let confirm = $state('');
  let error = $state('');
  let saving = $state(false);
  let invalid = $state<'' | 'current' | 'new'>('');
  let currentInput: HTMLInputElement;
  let newInput: HTMLInputElement;
  let confirmInput: HTMLInputElement;

  async function save(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    error = newPasswordProblem(password, confirm);
    if (error) {
      invalid = 'new';
      shake(newInput, confirmInput);
      return;
    }
    saving = true;
    try {
      await changePassword(current, password);
    } catch (failure) {
      const wrong = (failure instanceof ApiError) && (failure.status === 401);
      error = wrong ? 'The current password is wrong.' : errorText(failure);
      if (wrong) {
        invalid = 'current';
        shake(currentInput);
      }
      return;
    } finally {
      saving = false;
    }
    toast('password changed');
    onclose();
  }
</script>

<Modal id="passwordModal" titleId="passwordModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="passwordModalTitle">Change password</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <form id="passwordForm" class="modal-body" onsubmit={(event) => void save(event)} oninput={() => (invalid = '')}>
    <input type="text" name="username" autocomplete="username" value="admin" hidden />
    <label class="field" for="passwordCurrent"
      ><span>Current password</span>
      <input type="password" id="passwordCurrent" autocomplete="current-password" aria-invalid={invalid === 'current'} bind:this={currentInput} bind:value={current} /></label
    >
    <label class="field" for="passwordNew"
      ><span>New password</span>
      <input type="password" id="passwordNew" autocomplete="new-password" placeholder="At least 8 characters" aria-invalid={invalid === 'new'} bind:this={newInput} bind:value={password} /></label
    >
    <label class="field" for="passwordConfirm"
      ><span>Confirm new password</span>
      <input type="password" id="passwordConfirm" autocomplete="new-password" aria-invalid={invalid === 'new'} bind:this={confirmInput} bind:value={confirm} /></label
    >
    <p class="sub">Every other browser logged in to this dashboard is logged out.</p>
    <p class="rem-error" role="alert">{error}</p>
  </form>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" type="submit" form="passwordForm" disabled={saving}>Change password</button>
  {/snippet}
</Modal>
