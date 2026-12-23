<script lang="ts">
  /* One item on a month-view day: coloured by kind, its game on the left edge, an end day as an outline, a
     projected cycle faded and one done by every account in scope struck through. One line, cut with an ellipsis;
     the full name is in its tooltip and the day panel. */
  import type { DayChip } from '../../../lib/calendar/month/calendarMonth';
  import { GAME_TAG } from '../../../lib/gameTags';

  interface Props {
    chip: DayChip;
  }

  let { chip }: Props = $props();

  const occurrence = $derived(chip.occurrence);
</script>

<div
  class="cal-chip g-{occurrence.game}"
  class:endchip={chip.endOnly}
  class:proj={occurrence.projected}
  class:done={occurrence.done}
  class:ev={!chip.endOnly && (occurrence.kind === 'ev')}
  class:rm={!chip.endOnly && (occurrence.kind === 'rm')}
  class:ch={!chip.endOnly && (occurrence.kind === 'ch')}
  class:bn={!chip.endOnly && (occurrence.kind === 'bn')}
  class:no={!chip.endOnly && (occurrence.kind === 'no')}
  title={chip.title}
>
  <b>{GAME_TAG[occurrence.game]}</b> {chip.label}
</div>
