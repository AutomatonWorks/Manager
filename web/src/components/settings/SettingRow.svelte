<script lang="ts">
  /* One setting: label and help on the left, the control on the right (Ultra's .settings-row / .switch). */
  import NumberStepper from './NumberStepper.svelte';
  import StageSelect from './StageSelect.svelte';
  import MultiChoice from './MultiChoice.svelte';
  import { controlType, type FieldDef, type StageCatalog, type StagePick } from '../../lib/settings/settingsSchema';

  interface Props {
    field: FieldDef;
    stages: StageCatalog | undefined;
    value: unknown;
    disabled: boolean;
    fixed?: string;
    onchange: (value: unknown) => void;
  }

  let { field, stages, value, disabled, fixed, onchange }: Props = $props();

  const control = $derived(controlType(field));
  const choices = $derived(field.choices ?? []);
  const choiceIndex = $derived(choices.findIndex((choice) => choice.value === value));
  const controlId = $derived(`setting-${field.key}`);

  // an unset or unrecognised value must not silently show as the first option, which would make Save write
  // something nobody chose
  const placeholder = $derived(
    (value === null) || (value === undefined) || (value === '') ? 'Not set' : `Unrecognised: ${String(value)}`,
  );
</script>

<div class="settings-row">
  {#if control === 'multi_choice'}
    <MultiChoice {field} {value} {disabled} {onchange} />
  {:else}
    <div>
      <label for={controlId}>{field.label}</label>
      {#if field.help}
        <div class="desc">{field.help}</div>
      {/if}
      {#if (control === 'bool') && (fixed !== undefined)}
        <div class="desc">{fixed}</div>
      {/if}
    </div>
    {#if control === 'bool'}
      <label class="switch">
        <input id={controlId} type="checkbox" checked={value === true} disabled={disabled || (fixed !== undefined)} onchange={(event) => onchange(event.currentTarget.checked)} />
        <span class="track"></span>
      </label>
    {:else if control === 'number'}
      <NumberStepper id={controlId} {value} min={field.min ?? null} max={field.max ?? null} {disabled} {onchange} />
    {:else if fixed !== undefined}
      <select id={controlId} disabled>
        <option>{fixed}</option>
      </select>
    {:else if control === 'choice'}
      <select id={controlId} value={String(choiceIndex)} {disabled} onchange={(event) => onchange(choices[Number(event.currentTarget.value)].value)}>
        {#if choiceIndex === -1}
          <option value="-1" disabled>{placeholder}</option>
        {/if}
        {#each choices as choice, index (index)}
          <option value={String(index)}>{choice.label}</option>
        {/each}
      </select>
    {:else if control === 'stage'}
      <StageSelect id={controlId} {stages} value={(value as StagePick | null) ?? null} {disabled} {onchange} />
    {:else}
      <span class="desc">This Automaton Manager cannot edit a "{field.type}" setting.</span>
    {/if}
  {/if}
</div>
