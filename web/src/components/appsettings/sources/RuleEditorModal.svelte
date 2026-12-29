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
  const ACTIONS: [RuleAction, string, string][] = [
    ['hide', 'Hide', 'Not shown anywhere and never notifies'],
    ['mute', 'Mute', 'Shown as usual, never notifies'],
  ];

  function save(): void {
    if (draft.text.trim() === '') {
      error = 'The title text is required.';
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
      <div class="seg" role="group" aria-label="Title match">
        {#each MATCHES as [key, label] (key)}
          <button type="button" class="seg-btn" class:active={draft.match === key} aria-pressed={draft.match === key} onclick={() => (draft.match = key)}>{label}</button>
        {/each}
      </div>
      <input type="text" aria-label="Title text" aria-invalid={error !== ''} oninput={() => (error = '')} bind:this={textInput} placeholder={(draft.match === 'contains') ? 'e.g. tcg' : 'e.g. ^genius invokation'} bind:value={draft.text} />
    </div>
    <p class="sub rem-note match-note">
      {(draft.match === 'contains')
        ? 'Matches titles holding these words, ignoring case and punctuation.'
        : 'A Python regular expression, case-insensitive, run on the title as published.'}
    </p>
    <div class="seg" role="group" aria-label="Action">
      {#each ACTIONS as [key, label, tip] (key)}
        <button type="button" class="seg-btn" class:active={draft.action === key} aria-pressed={draft.action === key} title={tip} onclick={() => (draft.action = key)}>{label}</button>
      {/each}
    </div>
    <p class="sub action-note">
      Hide to keep an item out of the calendar.<br />
      Mute to keep it shown but don't get notified.
    </p>
    <p class="rem-error" role="alert">{error}</p>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" onclick={save}>{isNew ? 'Add' : 'Apply'}</button>
  {/snippet}
</Modal>

<style>
  .match-note {
    margin-bottom: 14px;
  }

  .action-note {
    margin: 8px 0 0;
  }
</style>
