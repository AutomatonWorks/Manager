<script lang="ts">
  /* One option of a Dropdown: a tick when selected, or a checkbox where several can be. */
  import type { CheckState } from '../../lib/accountFilter';
  import type { DropdownOption } from '../../lib/dialogs/dropdown';

  interface Props {
    id: string;
    option: DropdownOption;
    selected: boolean;
    highlighted: boolean;
    /** outline the highlighted row: it was reached with the keyboard */
    outlined: boolean;
    /** the checkbox's state, or null for a plain tick */
    check: CheckState | null;
    onhover: (event: PointerEvent) => void;
    onpick: () => void;
    onkey: (event: KeyboardEvent) => void;
  }

  let { id, option, selected, highlighted, outlined, check, onhover, onpick, onkey }: Props = $props();
</script>

<li
  {id}
  class="dropdown-option"
  class:on={selected}
  class:hover={highlighted}
  class:outlined
  role="option"
  aria-selected={selected}
  onpointermove={onhover}
  onclick={onpick}
  onkeydown={onkey}
>
  {#if check !== null}
    <span class="check" class:filled={check !== 'none'} data-check={check} aria-hidden="true">
      {#if check !== 'none'}
        <svg width="12" height="12" viewBox="0 0 12 12"><path d={(check === 'all') ? 'M2 6.5l2.5 2.5 5.5-6' : 'M2.5 6h7'} fill="none" stroke="currentColor" stroke-width="2" /></svg>
      {/if}
    </span>
  {:else if selected}
    <svg class="tick" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7.5l3 3 7-7" fill="none" stroke="currentColor" stroke-width="2" /></svg>
  {:else}
    <span></span>
  {/if}
  <span class="dropdown-option-label">{option.label}</span>
  {#if option.count}<span class="dropdown-option-count">{option.count}</span>{/if}
  {#if option.description}<span class="dropdown-option-desc">{option.description}</span>{/if}
  {#if option.badges}
    <span class="game-badges">
      {#each option.badges as badge (badge)}
        <span>{badge}</span>
      {/each}
    </span>
  {/if}
</li>

<style>
  .dropdown-option {
    display: grid;
    grid-template-columns: 18px 1fr auto;
    align-items: center;
    gap: 4px 10px;
    padding: 8px 10px;
    border-radius: 3px;
    cursor: pointer;
    white-space: nowrap;
  }

  .dropdown-option.hover {
    background: var(--panel2);
  }

  .dropdown-option.on {
    background: var(--accent-bg);
  }

  .dropdown-option.outlined {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  .tick {
    grid-row: 1 / span 2;
    color: var(--accent);
  }

  .check {
    display: grid;
    place-items: center;
    width: 16px;
    height: 16px;
    border: 1px solid var(--faint);
    border-radius: 3px;
    background: var(--panel);
    color: var(--panel);
  }

  .check.filled {
    border-color: var(--accent);
    background: var(--accent);
  }

  .dropdown-option-label {
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .dropdown-option-count {
    grid-row: 1 / span 2;
    grid-column: 3;
    color: var(--faint);
    font-size: 12px;
  }

  .dropdown-option-desc {
    grid-column: 2;
    color: var(--dim);
    font-size: 12px;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .game-badges {
    grid-column: 2 / -1;
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  .game-badges span {
    padding: 1px 5px;
    border: 1px solid var(--accent-line);
    border-radius: 3px;
    background: var(--accent-bg);
    color: var(--fg);
    font-size: 11px;
    font-weight: 600;
    line-height: 14px;
  }
</style>
