<script lang="ts">
  import type { FieldDef } from '../../lib/settings/settingsSchema';

  interface Props {
    field: FieldDef;
    value: unknown;
    disabled: boolean;
    onchange: (value: (string | number)[]) => void;
  }

  let { field, value, disabled, onchange }: Props = $props();
  const choices = $derived(field.choices ?? []);
  const selected: (string | number)[] = $derived(Array.isArray(value) ? value : []);

  function toggle(id: string | number, checked: boolean): void {
    const next = checked ? [...selected, id] : selected.filter((item) => item !== id);
    onchange(next.sort((a, b) => {
      if ((typeof a === 'number') && (typeof b === 'number')) {
        return a - b;
      }
      return String(a).localeCompare(String(b));
    }));
  }
</script>

<details>
  <summary>{field.label} ({selected.length}/{choices.length})</summary>
  {#if field.help}
    <div class="desc">{field.help}</div>
  {/if}
  <div class="choices">
    {#each choices as choice (choice.value)}
      <label>
        <input type="checkbox" {disabled} checked={selected.includes(choice.value)}
          onchange={(event) => toggle(choice.value, event.currentTarget.checked)} />
        {choice.label}
      </label>
    {/each}
  </div>
</details>

<style>
  summary {
    cursor: pointer;
  }

  .choices {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr));
    max-height: 32vh;
    overflow-y: auto;
    margin-top: 6px;
  }

  label {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 32px;
  }
</style>
