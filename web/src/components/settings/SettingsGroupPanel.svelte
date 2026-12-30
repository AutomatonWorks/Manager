<script lang="ts">
  /* One group of the automaton's account form, as a boxed panel with a header strip (none for an untitled group).
     Rows tied to a choice hide (shown_when) or grey out with a text of their own (fixed_when), and an option can depend on one (choice_when); rows tied to a switch
     (disabled_by, enabled_by) grey out, as in the automaton's own form. A group's toggle is a switch in its header that greys out the rest of the group while it is off. */
  import SettingRow from './SettingRow.svelte';
  import { boundedField, controlType, fixedText, isDisabled, isShown, isToggledOff, offeredField, type SettingValues, type SettingsGroup, type StageCatalog } from '../../lib/settings/settingsSchema';

  interface Props {
    group: SettingsGroup;
    stages: StageCatalog | undefined;
    values: SettingValues;
    onchange: (key: string, value: unknown) => void;
  }

  let { group, stages, values, onchange }: Props = $props();

  // the switch needs the header to sit in, so an untitled group keeps its toggle as a plain row
  const toggleField = $derived(group.title ? group.fields.find((field) => (field.key === group.toggle) && (controlType(field) === 'bool')) : undefined);
  const rows = $derived(group.fields.filter((field) => field !== toggleField));
  const off = $derived((toggleField !== undefined) && isToggledOff(group, values));
</script>

<div class="line-group">
  {#if group.title}
    <div class="line-group-head">
      <span>{group.title}</span>
      {#if toggleField}
        <label class="switch group-toggle" title={toggleField.label}>
          <input type="checkbox" aria-label="{toggleField.label} {group.title}" checked={values[toggleField.key] === true}
            onchange={(event) => onchange(toggleField.key, event.currentTarget.checked)} />
          <span class="track"></span>
        </label>
      {/if}
    </div>
  {/if}
  <div class="line-group-body" class:toggled-off={off}>
    {#each rows as field (field.key)}
      {#if isShown(field, values)}
        <SettingRow
          field={offeredField(boundedField(field, values), values)}
          {stages}
          value={values[field.key]}
          fixed={fixedText(field, values)}
          disabled={off || isDisabled(field, values)}
          onchange={(next) => onchange(field.key, next)}
        />
      {/if}
    {/each}
  </div>
</div>
