<script lang="ts">
  /* The two lists of the stage modal (Ultra's zzzTypeList and zzzStageList): a stage type, then one of its stages.
     Each list is one Tab stop (its picked option, else its first); the arrows, Home and End pick inside it. */
  import { tick } from 'svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';

  interface ListedType {
    id: number;
    name: string;
    stages: { id: number; name: string; burnout?: boolean }[];
  }

  interface Props {
    types: ListedType[];
    typeId: number | null;
    stageId: number | null;
    loading: boolean;
    onselecttype: (typeId: number) => void;
    onselectstage: (stageId: number) => void;
  }

  let { types, typeId, stageId, loading, onselecttype, onselectstage }: Props = $props();

  let typeList = $state<HTMLElement>();
  let stageList = $state<HTMLElement>();

  const stages = $derived(types.find((type) => type.id === typeId)?.stages ?? []);
  const typeStop = $derived(tabStop(types.map((type) => type.id), typeId));
  const stageStop = $derived(tabStop(stages.map((stage) => stage.id), stageId));

  function tabStop(ids: number[], picked: number | null): number | undefined {
    return ((picked !== null) && ids.includes(picked)) ? picked : ids[0];
  }

  const STEPS: Record<string, (index: number, last: number) => number> = {
    ArrowDown: (index, last) => Math.min(index + 1, last),
    ArrowUp: (index) => Math.max(index - 1, 0),
    Home: () => 0,
    End: (_index, last) => last,
  };

  async function onkey(event: KeyboardEvent, ids: number[], id: number, select: (id: number) => void, list?: HTMLElement): Promise<void> {
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      select(id);
      return;
    }
    const step = STEPS[event.key];
    if (step === undefined) {
      return;
    }
    event.preventDefault();
    const next = ids[step(ids.indexOf(id), ids.length - 1)];
    select(next);
    await tick();
    list?.querySelector<HTMLElement>(`[data-id="${next}"]`)?.focus();
  }
</script>

<div class="zzz-col">
  <div class="zzz-col-head">Stage Type</div>
  <div class="zzz-list" role="listbox" aria-label="Stage type" bind:this={typeList}>
    {#if loading}
      <div class="zzz-item empty loading"><SkeletonRows rows={4} /></div>
    {/if}
    {#each types as type (type.id)}
      <div
        class="zzz-item"
        class:active={type.id === typeId}
        role="option"
        aria-selected={type.id === typeId}
        data-id={type.id}
        tabindex={type.id === typeStop ? 0 : -1}
        onclick={() => onselecttype(type.id)}
        onkeydown={(event) => void onkey(event, types.map((entry) => entry.id), type.id, onselecttype, typeList)}
      >
        <span>{type.name}</span>
      </div>
    {/each}
  </div>
</div>
<div class="zzz-col">
  <div class="zzz-col-head">Stage</div>
  <div class="zzz-list" role="listbox" aria-label="Stage" bind:this={stageList}>
    {#if !loading && (stages.length === 0)}
      <div class="zzz-item empty">(no stages)</div>
    {/if}
    {#each stages as stage (stage.id)}
      <div
        class="zzz-item"
        class:active={stage.id === stageId}
        role="option"
        aria-selected={stage.id === stageId}
        data-id={stage.id}
        tabindex={stage.id === stageStop ? 0 : -1}
        onclick={() => onselectstage(stage.id)}
        onkeydown={(event) => void onkey(event, stages.map((entry) => entry.id), stage.id, onselectstage, stageList)}
      >
        <span>{stage.name}</span>
        {#if stage.burnout}
          <span class="zzz-burnout-badge">Burnout</span>
        {/if}
      </div>
    {/each}
  </div>
</div>
