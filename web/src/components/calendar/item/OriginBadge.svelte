<script lang="ts">
  /* Where an item came from (Ultra's paintOriginBadge), at the start of the item modal's title: a ring in the
     source's colour, dashed for an item that lives only here. The tooltip names the source, the other source's
     twin when there is one, and whether the user's edits pin it. */
  import Icon from '../../icons/Icon.svelte';
  import { originBadge } from '../../../lib/calendar/editing/calendarFilters';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';

  let { item }: { item: CalendarRow | null } = $props();

  const badge = $derived(originBadge(item));
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<span class="origin-badge {badge.kind}" role="note" aria-label={badge.tip} data-tip={badge.tip} data-testid="origin-badge" tabindex="0"
  ><Icon glyph={(badge.kind === 'local') ? 'pencil' : 'source'} size="18px" /></span
>
