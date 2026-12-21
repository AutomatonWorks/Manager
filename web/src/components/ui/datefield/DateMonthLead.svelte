<script lang="ts">
  /* The weekday names, then the blanks that put the 1st under its own (Monday-first) weekday. Renders straight
     into the grid it is placed in. */
  import { WEEKDAYS, monthLeadBlanks } from '../../../lib/dates/datefieldGrid';

  interface Props {
    year: number;
    month: number;
  }

  let { year, month }: Props = $props();

  const blanks = $derived(Array.from({ length: monthLeadBlanks(year, month) }, (_, index) => index));
</script>

{#each WEEKDAYS as name (name)}
  <span class="datefield-dow">{name}</span>
{/each}
{#each blanks as index (index)}
  <span></span>
{/each}
