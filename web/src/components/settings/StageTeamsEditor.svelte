<script lang="ts">
  /* The team each stage plays with: one row per stage with its team and a remove button, and a row to add
     one. Adding a stage that is already listed changes its team instead of listing it twice. */
  import StageSelect from './StageSelect.svelte';
  import { stageName, type Choice, type StageCatalog, type StagePick, type StageTeam } from '../../lib/settingsSchema';

  interface Props {
    label: string;
    stages: StageCatalog | undefined;
    teams: Choice[];
    entries: StageTeam[];
    onchange: (entries: StageTeam[]) => void;
  }

  let { label, stages, teams, entries, onchange }: Props = $props();

  let newStage = $state<StagePick | null>(null);
  let newTeam = $state('');

  const teamValue = $derived(newTeam === '' ? String(teams[0]?.value ?? '') : newTeam);

  function setTeam(index: number, team: number): void {
    onchange(entries.map((entry, at) => (at === index ? { ...entry, team } : entry)));
  }

  function remove(index: number): void {
    onchange(entries.filter((_entry, at) => at !== index));
  }

  function add(): void {
    if ((newStage === null) || (teamValue === '')) {
      return;
    }
    const added = { ...newStage, team: Number(teamValue) };
    const others = entries.filter((entry) => (entry.type !== added.type) || (entry.stage !== added.stage));
    onchange([...others, added]);
    newStage = null;
  }
</script>

<div class="stage-teams">
  <div class="settings-row">
    <div>{label}</div>
  </div>
  {#each entries as entry, index (`${entry.type}-${entry.stage}`)}
    <div class="stage-team-row">
      <span class="stage-name">{stageName(stages, entry)}</span>
      <select aria-label="Team for {stageName(stages, entry)}" value={String(entry.team)} onchange={(event) => setTeam(index, Number(event.currentTarget.value))}>
        {#each teams as team (team.value)}
          <option value={String(team.value)}>{team.label}</option>
        {/each}
      </select>
      <button type="button" class="icon quiet row-del" title="Remove" aria-label="Remove {stageName(stages, entry)}" onclick={() => remove(index)}>&times;</button>
    </div>
  {:else}
    <div class="empty">No stage has its own team.</div>
  {/each}
  <div class="stage-team-add">
    <StageSelect id="stage-teams-new" {stages} value={newStage} disabled={false} onchange={(pick) => (newStage = pick)} />
    <select aria-label="Team" value={teamValue} onchange={(event) => (newTeam = event.currentTarget.value)}>
      {#each teams as team (team.value)}
        <option value={String(team.value)}>{team.label}</option>
      {/each}
    </select>
    <button type="button" disabled={newStage === null} onclick={add}>Add</button>
  </div>
</div>
