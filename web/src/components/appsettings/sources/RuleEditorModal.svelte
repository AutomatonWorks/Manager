<script lang="ts">
  /* Add or edit one filter rule in Settings > Sources: which game, source and type it looks at, how it matches the
     title ("contains" on the normalized title, or a regex on the raw one) and whether it hides or mutes. It edits
     the tab's draft; Settings' Save sends it, and a rule the server refuses (a bad regex) shows its reason there. A
     new rule's id is picked when the editor opens, so a retried Save never adds it twice. */
  import { untrack } from 'svelte';
  import Modal from '../../modal/Modal.svelte';
  import { calendar } from '../../../lib/calendar/calendar.svelte';
  import { newRuleId, RULE_SOURCE_LABELS } from '../../../lib/calendar/editing/calendarFilters';
  import { shake } from '../../../lib/motion/feedback';
  import { CATEGORIES } from '../../../lib/calendar/rows/calendarRows';
  import type { FilterRule, RuleAction, RuleMatch } from '../../../lib/calendar/calendarTypes';

  interface Props {
    /** id '' for a new rule */
    rule: FilterRule;
    onsave: (rule: FilterRule) => void;
    onclose: () => void;
  }

  let { rule, onsave, onclose }: Props = $props();

  const isNew = untrack(() => rule.id === '');
  let draft = $state(untrack(() => ({ ...rule, id: rule.id || newRuleId() })));
  let error = $state('');
  let textInput: HTMLInputElement;

  const MATCHES: [RuleMatch, string][] = [
    ['contains', 'Contains'],
    ['regex', 'Regex'],
  ];
  const ACTIONS: [RuleAction, string][] = [
    ['hide', 'Hide'],
    ['mute', 'Mute'],
  ];

  function save(): void {
    if (draft.text.trim() === '') {
      error = 'Enter title text.';
      textInput.focus();
      shake(textInput);
      return;
    }
    onsave($state.snapshot(draft));
    onclose();
  }
</script>

<Modal id="ruleEditorModal" titleId="ruleEditorTitle" {onclose}>
  {#snippet head()}
    <h2 id="ruleEditorTitle">{isNew ? 'New filter rule' : 'Edit filter rule'}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="field-row">
      <label class="field"
        ><span>Game</span>
        <select aria-label="Game" bind:value={draft.game}>
          <option value="any">Any game</option>
          {#each calendar.payload?.games ?? [] as game (game.key)}
            <option value={game.key}>{game.label}</option>
          {/each}
        </select></label
      >
      <label class="field"
        ><span>Source</span>
        <select aria-label="Source" bind:value={draft.source}>
          {#each Object.entries(RULE_SOURCE_LABELS) as [key, label] (key)}
            <option value={key}>{label}</option>
          {/each}
        </select></label
      >
      <label class="field"
        ><span>Type</span>
        <select aria-label="Type" bind:value={draft.category}>
          <option value="any">Any type</option>
          {#each CATEGORIES as [key, label] (key)}
            <option value={key}>{label}</option>
          {/each}
        </select></label
      >
    </div>
    <div class="field">
      <span>Title</span>
      <div class="rule-line">
        <div class="option-pair" role="group" aria-label="Title match">
          {#each MATCHES as [key, label] (key)}
            <button type="button" aria-pressed={draft.match === key} onclick={() => (draft.match = key)}>{label}</button>
          {/each}
        </div>
        <input type="text" aria-label="Title text" aria-invalid={error !== ''} aria-describedby={error ? 'ruleError' : 'matchHelp'}
          oninput={() => (error = '')} bind:this={textInput} bind:value={draft.text}
          placeholder={(draft.match === 'contains') ? 'e.g. tcg' : 'e.g. ^genius invokation'} />
      </div>
      {#if error}
        <p id="ruleError" class="rem-error" role="alert">{error}</p>
      {/if}
      <p class="sub" id="matchHelp">
        {draft.match === 'contains' ? 'Ignores case and punctuation.' : 'Python regex on the original title. Ignores case.'}
      </p>
    </div>
    <div class="field action">
      <span id="ruleAction">Action</span>
      <div class="rule-line">
        <div class="option-pair" role="group" aria-labelledby="ruleAction" aria-describedby="actionHelp">
          {#each ACTIONS as [key, label] (key)}
            <button type="button" aria-pressed={draft.action === key} onclick={() => (draft.action = key)}>{label}</button>
          {/each}
        </div>
        <p class="sub" id="actionHelp" aria-live="polite">
          {draft.action === 'hide' ? 'Hide from the calendar and silence notifications.' : 'Keep visible without notifications.'}
        </p>
      </div>
    </div>
  </div>
  {#snippet foot()}
    <span class="sub save-note">Save in Settings to activate.</span>
    <button onclick={onclose}>Cancel</button>
    <button class="primary" onclick={save}>{isNew ? 'Add rule' : 'Apply'}</button>
  {/snippet}
</Modal>

<style>
  .field > span {
    font-size: 14px;
    color: var(--heading);
  }

  .rule-line {
    display: flex;
    gap: 8px;
  }

  .rule-line input {
    flex: 1;
    min-width: 0;
  }

  .action {
    margin-bottom: 0;
  }

  .action .rule-line {
    align-items: center;
    gap: 12px;
  }

  .save-note {
    margin-right: auto;
    align-self: center;
  }

  @media (max-width: 540px) {
    .field-row {
      flex-wrap: wrap;
      row-gap: 0;
    }

    .field-row .field {
      flex-basis: 124px;
    }

    .rule-line, .action .rule-line {
      flex-direction: column;
      align-items: stretch;
      gap: 6px;
    }

    .rule-line input {
      flex: auto;
    }

    .save-note {
      flex-basis: 100%;
    }
  }
</style>
