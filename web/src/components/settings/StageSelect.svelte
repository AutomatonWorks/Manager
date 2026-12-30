<script lang="ts">
  /* The preset stage: one of the types it may be, then one of its stages, or None. */
  import { presetTypes, stageType, type StageCatalog, type StagePick } from '../../lib/settings/settingsSchema';

  interface Props {
    id: string;
    stages: StageCatalog | undefined;
    value: StagePick | null;
    disabled: boolean;
    onchange: (value: StagePick | null) => void;
  }

  let { id, stages, value, disabled, onchange }: Props = $props();

  const types = $derived(presetTypes(stages, value));
  const currentType = $derived(value === null ? undefined : stageType(stages, value.type));

  function chooseType(text: string): void {
    if (text === '') {
      onchange(null);
      return;
    }
    const type = stageType(stages, Number(text));
    const first = type?.stages[0];
    if ((type !== undefined) && (first !== undefined)) {
      onchange({ type: type.id, stage: first.id });
    }
  }
</script>

<span class="stage-pick">
  <select {id} aria-label="Stage type" value={value === null ? '' : String(value.type)} {disabled} onchange={(event) => chooseType(event.currentTarget.value)}>
    <option value="">None</option>
    {#each types as type (type.id)}
      <option value={String(type.id)}>{type.name}</option>
    {/each}
  </select>
  {#if (value !== null) && (currentType !== undefined)}
    <select
      aria-label="Stage"
      value={String(value.stage)}
      {disabled}
      onchange={(event) => onchange({ type: currentType.id, stage: Number(event.currentTarget.value) })}
    >
      {#each currentType.stages as stage (stage.id)}
        <option value={String(stage.id)}>{stage.name}</option>
      {/each}
    </select>
  {/if}
</span>
