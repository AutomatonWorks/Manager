<script lang="ts">
  /* The Run pane (Ultra's clients/pickers.js + run_row.js): Game, Launch mode / macro, the cogwheel for the
     automaton's settings, and Run. Ultra's End action picker and + Queue button slot in after the mode
     picker and after Run once the run contract carries a finish action and the queue exists. */
  import { errorText, refusalText, sendCommand, type ClientInfo } from '../../lib/api';
  import { automatonLabels, canPick, isMacroPick, runData, runOptions, settingsBlock } from '../../lib/clients';
  import { showMessage, toast } from '../../lib/dialogs.svelte';
  import { refreshAfterAction } from '../../lib/live.svelte';

  interface Props {
    client: ClientInfo;
    onsettings: (automatonId: string) => void;
  }

  let { client, onsettings }: Props = $props();

  let chosenAutomaton = $state('');
  let chosenPick = $state('');
  let sending = $state(false);

  // a pick that vanished from the client's data falls back instead of pointing at nothing
  const automatonId = $derived(
    client.automatons.some((entry) => entry.id === chosenAutomaton) ? chosenAutomaton : (client.automatons[0]?.id ?? ''),
  );
  const entry = $derived(client.automatons.find((candidate) => candidate.id === automatonId));
  const labels = $derived(automatonLabels(client.automatons));
  const groups = $derived(runOptions(entry?.manifest));
  const pick = $derived(canPick(groups, chosenPick) ? chosenPick : '');
  const problem = $derived(entry?.status.state === 'broken' ? entry.status.problem : '');
  const cogBlock = $derived(settingsBlock(client.online, entry));

  function chooseAutomaton(id: string): void {
    chosenAutomaton = id;
    chosenPick = '';
  }

  async function run(): Promise<void> {
    const data = runData(automatonId, pick);
    if (data === null) {
      return;
    }
    sending = true;
    try {
      const result = await sendCommand(client.clientId, 'run', data);
      if (result.ok) {
        toast('run: accepted');
      } else {
        await showMessage('run failed', refusalText(result));
      }
    } catch (error) {
      // a failed command is not a status blip: it must not vanish after 2 s
      await showMessage('Command failed', `run on this client: ${errorText(error)}`);
    } finally {
      sending = false;
      void refreshAfterAction();
    }
  }
</script>

<div class="client-actions">
  <label class="sel-field f-auto">
    <span>Game</span>
    <select class="sel-auto" value={automatonId} onchange={(event) => chooseAutomaton(event.currentTarget.value)}>
      {#each client.automatons as automaton (automaton.id)}
        <option value={automaton.id} title={automaton.id}>{labels.get(automaton.id)}</option>
      {:else}
        <option value="">(no automatons)</option>
      {/each}
    </select>
  </label>
  <label class="sel-field f-mode">
    <span>{isMacroPick(pick) ? 'Macro' : 'Launch mode'}</span>
    <select class="sel-mode" value={pick} onchange={(event) => (chosenPick = event.currentTarget.value)}>
      <option value="" disabled>Select an option</option>
      {#if problem}
        <option value="" disabled>{problem}</option>
      {/if}
      {#each groups as group (group.label)}
        <optgroup label={group.label}>
          {#each group.options as option (option.value)}
            <option value={option.value} disabled={option.disabled}>{option.label}</option>
          {/each}
        </optgroup>
      {/each}
    </select>
  </label>
  <button
    class="icon quiet btn-cog"
    disabled={cogBlock !== ''}
    title={cogBlock || `Settings for ${automatonId}`}
    aria-label={cogBlock || `Settings for ${automatonId}`}
    onclick={() => onsettings(automatonId)}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
      ><circle cx="12" cy="12" r="3.2" /><path
        d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1A1.7 1.7 0 0 0 8.9 19a1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.6 8.9a1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"
      /></svg
    >
  </button>
  <button class="primary" disabled={!client.online || (pick === '') || sending} onclick={run}>Run</button>
</div>
