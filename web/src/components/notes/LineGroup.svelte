<script lang="ts">
  /* One game's boxed panel in the note-lines modal (Ultra's renderLinesManager): a switch per line label, ON =
     visible. Genshin's "Weekly boss discounts" line is followed by how many bosses the player actually farms. */
  import { manageableLabels } from '../../lib/notes/notesLines';

  interface Props {
    gameKey: string;
    title: string;
    labels: string[];
    hidden: string[];
    /** the farmed-bosses target, null when the thresholds did not load */
    bossTarget: number | null;
    ontoggle: (label: string, hidden: boolean) => void;
    onboss: (target: number) => void;
  }

  let { gameKey, title, labels, hidden, bossTarget, ontoggle, onboss }: Props = $props();

  const BOSS_LINE = 'Weekly boss discounts';
  const MIN_BOSSES = 1;
  const MAX_BOSSES = 3;

  const rows = $derived(manageableLabels(labels, hidden));

  function setBosses(input: HTMLInputElement): void {
    let target = parseInt(input.value, 10);
    if (Number.isNaN(target)) {
      target = MAX_BOSSES;
    }
    target = Math.min(MAX_BOSSES, Math.max(MIN_BOSSES, target));
    input.value = String(target);
    onboss(target);
  }
</script>

<div class="line-group" data-testid="line-group" data-game={gameKey}>
  <div class="line-group-head">{title}</div>
  <div class="line-group-body">
    {#each rows as label (label)}
      <div class="settings-row">
        <div>{label}</div>
        <label class="switch">
          <input type="checkbox" aria-label={label} checked={!hidden.includes(label)} onchange={(event) => ontoggle(label, !event.currentTarget.checked)} />
          <span class="track"></span>
        </label>
      </div>
      {#if (gameKey === 'genshin') && (label === BOSS_LINE) && (bossTarget !== null)}
        <div class="settings-row">
          <div>Bosses farmed per week</div>
          <input
            type="number"
            aria-label="Bosses farmed per week"
            min={MIN_BOSSES}
            max={MAX_BOSSES}
            step="1"
            style="width: 60px"
            value={bossTarget}
            onchange={(event) => setBosses(event.currentTarget)}
          />
        </div>
      {/if}
    {/each}
  </div>
</div>
