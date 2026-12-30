<script lang="ts">
  /* One game's boxed panel in the note-lines modal (Ultra's renderLinesManager): a switch per line label, ON =
     visible. Genshin's "Weekly boss discounts" line is followed by how many bosses the player actually farms. */
  import { manageableLabels } from '../../lib/notes/notesLines';

  interface Props {
    gameKey: string;
    title: string;
    labels: string[];
    /** the saved hidden labels: they fix which rows exist and in what order */
    savedHidden: string[];
    /** the hidden labels as the unsaved switches leave them */
    hidden: string[];
    /** the farmed-bosses target, null when the thresholds did not load */
    bossTarget: number | null;
    ontoggle: (label: string, hidden: boolean) => void;
    onboss: (target: number) => void;
  }

  let { gameKey, title, labels, savedHidden, hidden, bossTarget, ontoggle, onboss }: Props = $props();

  const BOSS_LINE = 'Weekly boss discounts';
  const BOSS_CHOICES = [1, 2, 3];

  const rows = $derived(manageableLabels(labels, savedHidden));
</script>

<div class="line-group" data-testid="line-group" data-game={gameKey}>
  <div class="line-group-head">{title}</div>
  <div class="line-group-body">
    {#each rows as label (label)}
      <label class="settings-row tracker-row">
        <div>{label}</div>
        <span class="switch">
          <input type="checkbox" aria-label={label} checked={!hidden.includes(label)} onchange={(event) => ontoggle(label, !event.currentTarget.checked)} />
          <span class="track"></span>
        </span>
      </label>
      {#if (gameKey === 'genshin') && (label === BOSS_LINE) && (bossTarget !== null)}
        <div class="settings-row boss-row">
          <div>Bosses farmed per week</div>
          <div class="seg" role="group" aria-label="Bosses farmed per week">
            {#each BOSS_CHOICES as bosses (bosses)}
              <button type="button" class="seg-btn" class:active={bossTarget === bosses} aria-pressed={bossTarget === bosses} onclick={() => onboss(bosses)}>{bosses}</button>
            {/each}
          </div>
        </div>
      {/if}
    {/each}
  </div>
</div>

<style>
  .tracker-row {
    cursor: pointer;
  }

  /* stays beside its label on a phone, where other rows stack */
  .boss-row {
    flex-direction: row;
    align-items: center;
    padding-left: 16px;
  }

  .boss-row .seg {
    align-self: center;
    margin: 0;
  }

  .boss-row .seg-btn {
    flex: none;
    padding: 4px 12px;
  }
</style>
