<script lang="ts">
  /* One group of the automaton's account form, as a boxed panel with a header strip. Rows tied to a choice
     (shown_when) hide; rows tied to a switch (disabled_by) grey out, as in the automaton's own form. */
  import SettingRow from './SettingRow.svelte';
  import StageTeamsEditor from './StageTeamsEditor.svelte';
  import { isDisabled, isShown, teamChoices, type SettingValues, type SettingsGroup, type StageCatalog } from '../../lib/settingsSchema';

  interface Props {
    group: SettingsGroup;
    stages: StageCatalog | undefined;
    values: SettingValues;
    onchange: (key: string, value: unknown) => void;
  }

  let { group, stages, values, onchange }: Props = $props();

  const teams = $derived(teamChoices(group));
</script>

<div class="line-group">
  <div class="line-group-head">{group.title}</div>
  <div class="line-group-body">
    {#each group.fields as field (field.key)}
      {#if isShown(field, values)}
        {#if field.type === 'stage_teams'}
          <StageTeamsEditor
            label={field.label}
            {stages}
            {teams}
            entries={(values[field.key] as never) ?? []}
            onchange={(next) => onchange(field.key, next)}
          />
        {:else}
          <SettingRow
            {field}
            {stages}
            value={values[field.key]}
            disabled={isDisabled(field, values)}
            onchange={(next) => onchange(field.key, next)}
          />
        {/if}
      {/if}
    {/each}
  </div>
</div>
