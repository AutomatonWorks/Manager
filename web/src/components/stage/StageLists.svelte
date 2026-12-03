<script lang="ts">
  /* The two lists of the stage modal (Ultra's zzzTypeList and zzzStageList): a stage type, then one of its stages. */
  import type { StageTypeInfo } from '../../lib/stageApi';

  interface Props {
    types: StageTypeInfo[];
    typeId: number | null;
    stageId: number | null;
    loading: boolean;
    onselecttype: (typeId: number) => void;
    onselectstage: (stageId: number) => void;
  }

  let { types, typeId, stageId, loading, onselecttype, onselectstage }: Props = $props();

  const stages = $derived(types.find((type) => type.id === typeId)?.stages ?? []);

  function activate(event: KeyboardEvent, action: () => void): void {
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      action();
    }
  }
</script>

<div class="zzz-col">
  <div class="zzz-col-head">Stage Type</div>
  <div class="zzz-list" role="listbox" aria-label="Stage type">
    {#if loading}
      <div class="zzz-item empty">Loading...</div>
    {/if}
    {#each types as type (type.id)}
      <div
        class="zzz-item"
        class:active={type.id === typeId}
        role="option"
        aria-selected={type.id === typeId}
        tabindex="0"
        onclick={() => onselecttype(type.id)}
        onkeydown={(event) => activate(event, () => onselecttype(type.id))}
      >
        <span>{type.name}</span>
      </div>
    {/each}
  </div>
</div>
<div class="zzz-col">
  <div class="zzz-col-head">Stage</div>
  <div class="zzz-list" role="listbox" aria-label="Stage">
    {#if !loading && (stages.length === 0)}
      <div class="zzz-item empty">(no stages)</div>
    {/if}
    {#each stages as stage (stage.id)}
      <div
        class="zzz-item"
        class:active={stage.id === stageId}
        role="option"
        aria-selected={stage.id === stageId}
        tabindex="0"
        onclick={() => onselectstage(stage.id)}
        onkeydown={(event) => activate(event, () => onselectstage(stage.id))}
      >
        <span>{stage.name}</span>
        {#if stage.burnout}
          <span class="zzz-burnout-badge">Burnout</span>
        {/if}
      </div>
    {/each}
  </div>
</div>
