<script lang="ts">
  /* One queued step, as columns: number, automaton, mode, stage, end action, on/off (Ultra's ui/steprow.js). The cells are
     the editor: the mode and the end action turn into a select in place, the stage re-opens its picker, and the
     number is a drag handle (Alt with the arrow keys moves it too). Escape or clicking away leaves a cell as it was. */
  import { tick } from 'svelte';
  import RunAccount from './RunAccount.svelte';
  import DragDots from '../controls/DragDots.svelte';
  import type { AutomatonEntry } from '../../lib/api';
  import { shortAutomaton, type PickedStage, type StageOpen, type StageTarget } from '../../lib/clients/clients';
  import type { QueueStep } from '../../lib/dashboard/dashboardState.svelte';
  import { finishShort } from '../../lib/runs/commands/finish';
  import { openRow } from '../../lib/motion/transitions';
  import { slideList, startListDrag } from '../../lib/motion/listDrag';
  import { endsInGame, queueFinishOptions, queueModeOptions, stepFinish, stepMode, stepStageTarget, usesAccountMode, withMode, withQueueFinish } from '../../lib/runs/queue/queueSteps';

  interface Props {
    clientId: string;
    online: boolean;
    /** stays with the step wherever it moves (lib/runs/queue/stepKeys.ts) */
    rowKey: string;
    step: QueueStep;
    index: number;
    /** its number in the run, null while it is switched off */
    number: number | null;
    /** the queue's last step, the only one whose end action may sleep the PC */
    last: boolean;
    /** The game stays open between steps of the same game, even when waiting. */
    endsBlock: boolean;
    entry: AutomatonEntry | undefined;
    onchange: (next: QueueStep) => void;
    /** these two absent in the schedule dialog, where their cells stay empty so both lists share columns */
    ontoggle?: () => void;
    ondelete?: () => void;
    onmove: (from: number, to: number) => void;
    onstage: (automatonId: string, target: StageTarget, open: StageOpen) => void;
  }

  let { clientId, online, rowKey, step, index, number, last, endsBlock, entry, onchange, ontoggle, ondelete, onmove, onstage }: Props = $props();

  let editing = $state<'mode' | 'finish' | null>(null);
  let gripEl: HTMLSpanElement;
  let selectEl: HTMLSelectElement | undefined = $state();

  const target = $derived(stepStageTarget(step, entry));
  const usesAccount = $derived(!!step.account || usesAccountMode(step.mode, entry));
  const modeText = $derived(stepMode(step, entry));
  const stageText = $derived(step.label || (target !== null ? 'Pick a stage...' : ''));
  const modeGroups = $derived(queueModeOptions(entry));
  const finish = $derived.by(() => {
    if (step.waitForUser && !last) {
      return 'wait';
    }
    return endsBlock ? stepFinish(step, entry, last) : 'continue';
  });
  // a mode that ends in the game never offers to close it
  const keepsGame = $derived(endsInGame(step.mode, entry));
  const choices = $derived(queueFinishOptions(endsBlock, last, keepsGame));
  const finishText = $derived(choices.find((option) => option.value === finish)?.label ?? finishShort(finish));

  function pickStage(next: QueueStep, initial: QueueStep | null): Promise<PickedStage | null> {
    const nextTarget = stepStageTarget(next, entry);
    if (nextTarget === null) {
      return Promise.resolve(null);
    }
    return new Promise((resolve) => onstage(next.automaton, nextTarget, { launchAccount: next.account, onFinish: next.onFinish, queue: { initial, resolve } }));
  }

  async function repick(): Promise<void> {
    const picked = await pickStage(step, step);
    if (picked !== null) {
      onchange({ ...step, ...picked });
    }
  }

  async function edit(cell: 'mode' | 'finish'): Promise<void> {
    if (editing === cell) {
      return;
    }
    editing = cell;
    await tick();
    selectEl?.focus();
    // drop the list on the same click that opened the cell, instead of needing a second one
    try {
      selectEl?.showPicker();
    } catch {
      // not everywhere, and not important
    }
  }

  async function chose(value: string): Promise<void> {
    const cell = editing;
    editing = null;
    if (cell === 'finish') {
      if (value && (value !== finish)) {
        onchange(withQueueFinish(step, value, endsBlock));
      }
      return;
    }
    if ((!value) || (value === step.mode)) {
      return;
    }
    const next = withMode(step, value, entry);
    if (stepStageTarget(next, entry) === null) {
      onchange(next);
      return;
    }
    // cancelling the pick leaves the step as it was
    const picked = await pickStage(next, null);
    if (picked !== null) {
      onchange({ ...next, ...picked });
    }
  }

  function cellKey(event: KeyboardEvent, open: () => void): void {
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      open();
    }
  }

  function gripKey(event: KeyboardEvent): void {
    const direction = event.key === 'ArrowUp' ? -1 : event.key === 'ArrowDown' ? 1 : 0;
    if ((direction === 0) || !event.altKey) {
      return;
    }
    event.preventDefault();
    slideList(gripEl, () => onmove(index - 1, index - 1 + direction));
  }
</script>

{#snippet editor(value: string, groups: { label: string; options: { value: string; label: string }[] }[])}
  <select
    class="qs-sel"
    bind:this={selectEl}
    {value}
    onchange={(event) => void chose(event.currentTarget.value)}
    onblur={() => (editing = null)}
    onkeydown={(event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        editing = null;
      }
    }}
  >
    {#each groups as group (group.label)}
      <optgroup label={group.label}>
        {#each group.options as option (option.value)}
          <option value={option.value}>{option.label}</option>
        {/each}
      </optgroup>
    {/each}
  </select>
{/snippet}

<div class="queue-row drag-row" class:off={step.disabled} data-key={rowKey} transition:openRow data-testid="queue-row">
  <span
    class="qs-num"
    bind:this={gripEl}
    tabindex="0"
    role="button"
    aria-label="Step {index}. Drag, or Alt with the arrow keys, to reorder"
    title="Drag to reorder"
    onpointerdown={(event) => startListDrag(event, gripEl, onmove)}
    onkeydown={gripKey}><DragDots /><span class="queue-num">{number ?? '-'}</span></span
  >
  <span class="qs-auto">
    <span class="tag">{shortAutomaton(step.automaton)}</span>
    {#if usesAccount}
      <RunAccount {clientId} automaton={step.automaton} selected={step} inRow
        available={online && !!entry?.manifest?.remoteOps.includes('accounts')}
        onchange={(target) => onchange({ automaton: step.automaton, mode: step.mode, onFinish: step.onFinish, waitForUser: step.waitForUser, ...target })} />
    {/if}
  </span>
  <span
    class="qs-mode qs-edit"
    tabindex="0"
    role="button"
    title="{modeText} (change what this runs)"
    onclick={() => void edit('mode')}
    onkeydown={(event) => cellKey(event, () => void edit('mode'))}
  >
    {#if editing === 'mode'}
      {@render editor(step.mode, modeGroups)}
    {:else}
      <span class="qs-txt">{modeText}</span>
    {/if}
    <!-- the same stage stacked under the mode, for cards too narrow for its column -->
    {#if stageText}
      <span
        class="qs-detail"
        class:qs-edit={target !== null}
        role="button"
        tabindex="-1"
        title={stageText}
        onclick={(event) => {
          event.stopPropagation();
          void repick();
        }}
        onkeydown={(event) => cellKey(event, () => void repick())}><span class="qs-txt">{stageText}</span></span
      >
    {/if}
  </span>
  {#if target !== null}
    <span
      class="qs-stage qs-edit"
      tabindex="0"
      role="button"
      title={step.label ? `${step.label} (change what it farms)` : 'Change what it farms'}
      onclick={() => void repick()}
      onkeydown={(event) => cellKey(event, () => void repick())}><span class="qs-txt">{stageText}</span></span
    >
  {:else}
    <span class="qs-stage" title={stageText || undefined}><span class="qs-txt">{stageText}</span></span>
  {/if}
  {#if !step.disabled}
    <span
      class="qs-finish qs-edit"
      class:waiting={finish === 'wait'}
      tabindex="0"
      role="button"
      title="{finishText} (change what happens to the game afterwards)"
      onclick={() => void edit('finish')}
      onkeydown={(event) => cellKey(event, () => void edit('finish'))}
    >
      {#if editing === 'finish'}
        {@render editor(finish, [{ label: 'When it finishes', options: choices }])}
      {:else}
        <span class="qs-txt">{finish === 'continue' ? 'Continue' : finishText}</span>
      {/if}
    </span>
  {:else}
    <span class="qs-finish"></span>
  {/if}
  <span class="qs-on">
    {#if ontoggle}
      <label class="switch" title={step.disabled ? 'Run this step again' : 'Skip this step, but keep it'}
        ><input type="checkbox" aria-label="Run step {index}: {shortAutomaton(step.automaton)} {modeText}" checked={!step.disabled} onchange={ontoggle} /><span class="track"
        ></span></label
      >
    {/if}
  </span>
  <span class="qs-del">
    {#if ondelete}
      <button class="icon quiet queue-del" title="Remove from the queue" aria-label="Remove from the queue" onclick={ondelete}>&times;</button>
    {/if}
  </span>
</div>
