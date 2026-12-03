<script lang="ts">
  /* The automatons as badges beside the hostname: green while the automaton is open, amber when its
     manifest is broken, greyed while the PC is offline (what it had is shown, none of it is current).
     The bubble (data-tip) says which automaton, both its versions and what it is doing. */
  import type { AutomatonEntry } from '../../lib/api';
  import { automatonLabels, badgeClass, badgeTip } from '../../lib/clients';

  let { automatons, online }: { automatons: AutomatonEntry[]; online: boolean } = $props();

  const labels = $derived(automatonLabels(automatons));
</script>

<span class="auto-badges" class:stale={!online}>
  {#each automatons as entry (entry.id)}
    <!-- focusable so a keyboard can open the bubble, the way a hover does -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <span class="tag {badgeClass(entry, online)}" tabindex="0" role="note" data-tip={badgeTip(entry, online)}>{labels.get(entry.id)}</span>
  {/each}
</span>
