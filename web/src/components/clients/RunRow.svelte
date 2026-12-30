<script lang="ts">
  /* The Run pane (Ultra's clients/pickers.js + run_row.js): Game, Launch mode / Macro, End action, the cogwheel for
     the automaton's settings, Run and + Queue. The picks are remembered on the manager (dashboardState), so the
     card reads the same on every device. The list is the macros while the game is open and the launch modes while it
     is closed, or both while a game that can switch accounts is open. Run needs the client online because it dispatches now; + Queue does not, since staging ahead for a
     machine about to be woken is the point. */
  import { type ClientInfo } from '../../lib/api';
  import ReportButton from './ReportButton.svelte';
  import RunAccount from './RunAccount.svelte';
  import { warmAutomaton } from '../../lib/clients/automatonCache';
  import { hasSeveralAccounts } from '../../lib/clients/accountLists.svelte';
  import { automatonLabels, isMacroPick, modeKey, runData, settingsBlock, stageTarget, type StageOpen, type StageTarget } from '../../lib/clients/clients';
  import { board, queueOf, setQueue, setSelection, type QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { finishConfirmation, finishOptions, inGameFinish } from '../../lib/runs/commands/finish';
  import { CHOOSE_ACCOUNT, MACRO_ONLY_NOW, QUEUE_TITLE } from '../../lib/runs/queue/queueSteps';
  import { type RunTarget } from '../../lib/locks/locks';
  import { runLockAnswer } from '../../lib/runs/commands/runLockCheck';
  import { dispatchRun } from '../../lib/runs/commands/runCommand';
  import { currentPick } from '../../lib/runs/commands/runPick';

  interface Props {
    client: ClientInfo;
    onsettings: (automatonId: string, account?: string) => void;
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
    /** a step was staged; `first` when the queue was empty */
    onqueued: (first: boolean) => void;
  }

  let { client, onsettings, onstage, onqueued }: Props = $props();

  let sending = $state(false);

  // Crossing the card to reach Settings should not start a closed game automaton.
  function warm(): void {
    if (client.online) {
      warmAutomaton(client.clientId, entry);
    }
  }

  const saved = $derived(board.selection[client.clientId] ?? {});
  const picked = $derived(currentPick(client, saved));
  const automatonId = $derived(picked.automatonId);
  const entry = $derived(picked.entry);
  const labels = $derived(automatonLabels(client.automatons));
  const gameOpen = $derived(picked.gameOpen);
  const groups = $derived(picked.groups);
  const pick = $derived(picked.pick);
  // ends_in_game modes leave the player in the game on purpose, so closing it would defeat them
  const endsInGame = $derived(picked.endsInGame);
  const finish = $derived(picked.finish);
  const problem = $derived(entry?.status.state === 'broken' ? entry.status.problem : '');
  const cogBlock = $derived(settingsBlock(client.online, entry));
  const macro = $derived(isMacroPick(pick));
  const launchTarget = $derived(picked.usesAccount ? picked.target : {});
  const needsAccount = $derived(picked.usesAccount && !picked.target.account && hasSeveralAccounts(client.clientId, automatonId));
  const host = $derived(client.name || client.clientId);
  // the list can hold launch modes, macros or both: a fixed label would be wrong half the time
  const modeLabel = $derived(macro || ((pick === '') && (gameOpen === true)) ? 'Macro' : 'Launch mode');

  function save(automaton: string, mode: string, onFinish: string): void {
    setSelection(client.clientId, { ...(automaton === automatonId ? picked.target : {}), automaton, mode, onFinish });
  }

  function chooseMode(value: string): void {
    const ends = entry?.manifest?.launchModes.find((mode) => mode.key === modeKey(value))?.endsInGame ?? false;
    save(automatonId, value, inGameFinish(saved.onFinish, ends));
  }

  async function run(): Promise<void> {
    // a run that farms a stage asks which one first; the stage modal sends it
    const stage = stageTarget(entry?.manifest, pick);
    if (stage !== null) {
      onstage(automatonId, stage, { onFinish: finish, launchAccount: launchTarget.account });
      return;
    }
    const data = runData(automatonId, pick);
    if (data === null) {
      return;
    }
    // the picks as they were clicked: the lock check can wait on the PC, and on the user
    const clientId = client.clientId;
    const account = launchTarget.account;
    const step = { ...data, ...launchTarget, onFinish: finish };
    const confirmation = finishConfirmation([{ onFinish: finish }], host);
    sending = true;
    try {
      // a run its lock stops asks first; past that, only what cannot be taken back afterwards does
      const target: RunTarget = 'macro' in data ? { kind: 'macro', id: data.macro } : { kind: 'mode', id: data.mode };
      const answer = entry !== undefined ? await runLockAnswer(clientId, entry, target, account) : 'run';
      if (answer === 'cancel') {
        return;
      }
      const lockOverride = answer === 'runAnyway' ? { ignoreLocks: true } : {};
      await dispatchRun(clientId, [{ ...step, ...lockOverride }], confirmation);
    } finally {
      sending = false;
    }
  }

  function stage(step: QueueStep): void {
    const wasEmpty = queueOf(client.clientId).length === 0;
    setQueue(client.clientId, [...queueOf(client.clientId), step]);
    onqueued(wasEmpty);
  }

  // same picker, queue variant: it resolves the pick for us to stage instead of dispatching it
  function queue(): void {
    const mode = modeKey(pick);
    if ((automatonId === '') || (mode === '')) {
      return;
    }
    const step: QueueStep = { ...launchTarget, automaton: automatonId, mode, onFinish: finish };
    const target = stageTarget(entry?.manifest, pick);
    if (target === null) {
      stage(step);
      return;
    }
    onstage(automatonId, target, {
      launchAccount: step.account,
      onFinish: finish,
      queue: {
        initial: null,
        resolve: (picked) => {
          if (picked !== null) {
            stage({ ...step, ...picked });
          }
        },
      },
    });
  }
</script>

<div class="run-fields">
  <label class="sel-field f-auto">
    <span>Game</span>
    <select class="sel-auto" value={automatonId} onchange={(event) => save(event.currentTarget.value, '', saved.onFinish ?? 'none')}>
      {#each client.automatons as automaton (automaton.id)}
        <option value={automaton.id} title={automaton.id}>{labels.get(automaton.id)}</option>
      {:else}
        <option value="">(no automatons)</option>
      {/each}
    </select>
  </label>
  {#if picked.usesAccount}
    <RunAccount clientId={client.clientId} automaton={automatonId} selected={picked.target}
      available={client.online && !!entry?.manifest?.remoteOps.includes('accounts')}
      onchange={(target) => setSelection(client.clientId, { automaton: automatonId, mode: pick, onFinish: finish, ...target })} />
  {/if}
  <label class="sel-field f-mode">
    <span>{modeLabel}</span>
    <select class="sel-mode" value={pick} onchange={(event) => chooseMode(event.currentTarget.value)}>
      <option value="" disabled>Select an option</option>
      {#if problem}
        <option value="" disabled>{problem}</option>
      {/if}
      {#each groups as group (group.label)}
        <optgroup label={group.label}>
          {#each group.options as option (option.value)}
            <option value={option.value}>{option.label}</option>
          {/each}
        </optgroup>
      {/each}
    </select>
  </label>
  <label class="sel-field f-finish">
    <span>End action</span>
    <select
      class="sel-finish"
      value={finish}
      title="What to do with the game when the run finishes"
      onchange={(event) => save(automatonId, pick, event.currentTarget.value)}
    >
      {#each finishOptions(true, endsInGame) as action (action.value)}
        <option value={action.value}>{action.label}</option>
      {/each}
    </select>
  </label>
</div>
<div class="queue-actions run-actions">
  <button class="primary" disabled={!client.online || (pick === '') || sending || needsAccount}
    onpointerenter={warm} onfocus={warm}
    title={needsAccount ? CHOOSE_ACCOUNT : ''} onclick={run}>Run</button>
  <ReportButton clientId={client.clientId} />
  <button disabled={(pick === '') || macro || needsAccount} onpointerenter={warm} onfocus={warm}
    title={macro ? MACRO_ONLY_NOW : needsAccount ? CHOOSE_ACCOUNT : QUEUE_TITLE} onclick={queue}>+ Queue</button>
  <button
    class="btn-cog"
    disabled={cogBlock !== ''}
    title={cogBlock || `Settings for ${automatonId}`}
    aria-label={cogBlock || `Settings for ${automatonId}`}
    onclick={() => onsettings(automatonId, launchTarget.account)}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
      ><circle cx="12" cy="12" r="3.2" /><path
        d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1A1.7 1.7 0 0 0 8.9 19a1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.6 8.9a1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"
      /></svg
    ><span>Game settings</span>
  </button>
</div>
