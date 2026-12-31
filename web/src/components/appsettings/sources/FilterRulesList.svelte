<script lang="ts">
  /* The filter rules of Settings > Sources: each rule with Edit and Delete, and Add. A rule HIDEs what
     it matches (shown nowhere, never notifies) or MUTEs it (shown, never notifies). Rules apply when the calendar
     is shown, never when it is stored, so deleting one brings its items straight back once saved. */
  import { onMount, untrack } from 'svelte';
  import RuleEditorModal from './RuleEditorModal.svelte';
  import { calendar } from '../../../lib/calendar/calendar.svelte';
  import { blankRule, ruleSummary } from '../../../lib/calendar/editing/calendarFilters';
  import type { FilterRule } from '../../../lib/calendar/calendarTypes';
  import { askConfirm } from '../../../lib/dialogs/dialogs.svelte';
  import { putRule, removeRule, type SourcesDraft } from '../../../lib/settings/sourcesDraft';

  interface Props {
    draft: SourcesDraft;
    /** a rule to open the editor on once, then forgotten through onstarted */
    startRule: FilterRule | null;
    onstarted: () => void;
  }

  let { draft = $bindable(), startRule, onstarted }: Props = $props();

  let editing = $state<FilterRule | null>(null);

  const gameLabels = $derived(Object.fromEntries((calendar.payload?.games ?? []).map((game) => [game.key, game.shortLabel])));
  const categoryLabels = $derived(calendar.payload?.categoryLabels ?? {});

  onMount(() => {
    editing = untrack(() => startRule);
    onstarted();
  });

  async function remove(rule: FilterRule): Promise<void> {
    const { action, condition, scope } = ruleSummary(rule, gameLabels, categoryLabels);
    if (await askConfirm('Delete the rule?', `${action} ${condition}\n${scope}`, 'Delete')) {
      removeRule(draft, rule.id);
    }
  }
</script>

<div class="line-group" data-testid="filter-rules">
  <div class="line-group-head">
    <span>Filter rules</span>
    <span class="spacer"></span>
    <button title="Add a rule that hides or mutes matching items" onclick={() => (editing = blankRule())}>Add rule</button>
  </div>
  <div class="line-group-body">
    {#each draft.rules as rule (rule.id)}
      {@const summary = ruleSummary(rule, gameLabels, categoryLabels)}
      <div class="rule-item" data-rule={rule.id}>
        <div class="rule-text">
          <div><strong>{summary.action}</strong> {summary.condition}</div>
          <div class="sub">{summary.scope}</div>
        </div>
        <span class="rule-actions">
          <button onclick={() => (editing = rule)}>Edit</button>
          <button class="source-danger" onclick={() => void remove(rule)}>Delete</button>
        </span>
      </div>
    {:else}
      <div class="empty">No rules defined.</div>
    {/each}
  </div>
</div>

{#if editing !== null}
  <RuleEditorModal rule={editing} onsave={(rule) => putRule(draft, rule)} onclose={() => (editing = null)} />
{/if}
