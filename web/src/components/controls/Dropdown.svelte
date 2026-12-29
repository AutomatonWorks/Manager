<script lang="ts">
  /* A labelled dropdown whose options carry a description and a count, which a native <select> cannot style (the
     Game notes Account filter). The button opens a listbox: Up/Down/Home/End move, Enter picks, Escape and a click
     outside close it, and focus goes back to the button. */
  import { tick } from 'svelte';
  import { includesAccount, toggleAccount } from '../../lib/accountFilter';
  import { moveHighlight, type DropdownOption } from '../../lib/dialogs/dropdown';
  import { pop } from '../../lib/motion/transitions';

  interface Props {
    /** the small uppercase label inside the button, also its accessible name */
    label: string;
    options: DropdownOption[];
    value: string;
    onchange: (id: string) => void;
    /** full width, on its own line */
    wide?: boolean;
    multipleAccounts?: boolean;
  }

  let { label, options, value, onchange, wide = false, multipleAccounts = false }: Props = $props();

  const uid = $props.id();
  let open = $state(false);
  let highlight = $state(0);
  let root: HTMLDivElement;
  let button: HTMLButtonElement;
  let list = $state<HTMLUListElement>();

  const ids = $derived(options.map((option) => option.id).filter(Boolean));
  const checked = $derived(ids.filter((id) => includesAccount(value, id)));
  const selected = $derived.by((): DropdownOption | undefined => {
    if (!multipleAccounts || (checked.length === ids.length)) {
      return multipleAccounts ? options[0] : (options.find((option) => option.id === value) ?? options[0]);
    }
    if (checked.length === 1) {
      return options.find((option) => option.id === checked[0]);
    }
    return { id: value, label: checked.length ? `${checked.length} accounts` : 'No accounts' };
  });

  function isSelected(id: string): boolean {
    if (!multipleAccounts) {
      return id === value;
    }
    return (id === '') ? (checked.length === ids.length) : checked.includes(id);
  }

  async function show(): Promise<void> {
    highlight = Math.max(0, options.findIndex((option) => option.id === value));
    open = true;
    await tick();
    list?.focus();
  }

  function hide(refocus: boolean): void {
    open = false;
    if (refocus) {
      button.focus();
    }
  }

  function pick(index: number): void {
    if (multipleAccounts) {
      onchange(toggleAccount(ids, value, options[index].id));
      return;
    }
    onchange(options[index].id);
    hide(true);
  }

  function onButtonKey(event: KeyboardEvent): void {
    if ((event.key === 'ArrowDown') || (event.key === 'ArrowUp')) {
      event.preventDefault();
      void show();
    }
  }

  function onListKey(event: KeyboardEvent): void {
    const next = moveHighlight(event.key, highlight, options.length);
    if (next !== null) {
      event.preventDefault();
      highlight = next;
      return;
    }
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      pick(highlight);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      hide(true);
    } else if (event.key === 'Tab') {
      hide(false);
    }
  }

  function onWindowDown(event: PointerEvent): void {
    if (open && !root.contains(event.target as Node)) {
      hide(false);
    }
  }
</script>

<svelte:window onpointerdown={onWindowDown} />

<div class="dropdown" class:wide bind:this={root}>
  <button
    type="button"
    class="dropdown-btn"
    class:open
    aria-haspopup="listbox"
    aria-expanded={open}
    aria-controls={`${uid}-list`}
    aria-label={`${label}: ${selected?.label ?? ''}`}
    bind:this={button}
    onclick={() => (open ? hide(true) : void show())}
    onkeydown={onButtonKey}
  >
    <span class="dropdown-label">{label}</span>
    {#if multipleAccounts && !wide}
      <span class="account-width">
        <span class="account-row">
          <span class="dropdown-value">{selected?.label}</span>
          {#if selected?.count}<span class="dropdown-count">{selected.count}</span>{/if}
        </span>
        {#each options as option (option.id)}
          <span class="account-row measure" aria-hidden="true">
            <span class="dropdown-value" data-text={option.label}></span>
            {#if option.count}<span class="dropdown-count" data-text={option.count}></span>{/if}
          </span>
        {/each}
        <span class="account-row measure" aria-hidden="true">
          <span class="dropdown-value" data-text="No accounts"></span>
        </span>
        <span class="account-row measure" aria-hidden="true">
          <span class="dropdown-value" data-text={`${ids.length} accounts`}></span>
        </span>
      </span>
    {:else}
      <span class="dropdown-value">{selected?.label ?? ''}</span>
      {#if selected?.count}<span class="dropdown-count">{selected.count}</span>{/if}
    {/if}
    <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d={open ? 'M2 8l4-4 4 4' : 'M2 4l4 4 4-4'} fill="none" stroke="currentColor" stroke-width="1.8" /></svg>
  </button>
  {#if open}
    <ul
      class="dropdown-menu"
      id={`${uid}-list`}
      role="listbox"
      aria-multiselectable={multipleAccounts || undefined}
      tabindex="-1"
      aria-label={label}
      aria-activedescendant={`${uid}-opt-${highlight}`}
      bind:this={list}
      onkeydown={onListKey}
      transition:pop
    >
      {#each options as option, index (option.id)}
        <li
          id={`${uid}-opt-${index}`}
          class="dropdown-option"
          class:on={isSelected(option.id)}
          class:hover={index === highlight}
          role="option"
          aria-selected={isSelected(option.id)}
          onpointermove={() => (highlight = index)}
          onclick={() => pick(index)}
          onkeydown={onListKey}
        >
          {#if isSelected(option.id)}
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7.5l3 3 7-7" fill="none" stroke="currentColor" stroke-width="2" /></svg>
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
        {#if option.separator}<li class="dropdown-sep" role="separator"></li>{/if}
      {/each}
    </ul>
  {/if}
</div>

<style>
  .dropdown {
    position: relative;
    min-width: 0;
  }

  .dropdown-btn {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    height: 36px;
    max-width: 100%;
    padding: 0 10px 0 12px;
    background: var(--accent-bg);
    border: 1px solid var(--accent-line);
    border-radius: var(--radius);
    color: var(--fg);
    font-size: 13px;
    cursor: pointer;
  }

  .dropdown-btn.open {
    border-color: var(--accent);
    box-shadow: 0 0 0 2px var(--accent-line);
  }

  .dropdown-btn svg {
    flex: none;
    color: var(--accent);
  }

  .dropdown-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: var(--accent);
  }

  .dropdown-value {
    min-width: 0;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Stack every possible selection in one grid cell so the widest sets the button width. */
  .account-width {
    display: grid;
    min-width: 0;
  }

  .account-row {
    grid-area: 1 / 1;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    min-width: 0;
  }

  .measure {
    visibility: hidden;
  }

  .measure [data-text]::before {
    content: attr(data-text);
  }

  .dropdown-count {
    color: var(--dim);
    font-size: 12px;
    white-space: nowrap;
  }

  .wide .dropdown-btn {
    display: flex;
    width: 100%;
  }

  .wide .dropdown-value {
    flex: 1;
    text-align: left;
  }

  .dropdown-menu {
    position: absolute;
    top: calc(100% + 4px);
    right: 0;
    z-index: 20;
    transform-origin: top right;
    min-width: 100%;
    max-width: min(360px, calc(100vw - 32px));
    margin: 0;
    padding: 4px;
    list-style: none;
    background: var(--panel);
    border: 1px solid var(--line2);
    border-radius: var(--radius);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.14);
    outline: none;
  }

  .wide .dropdown-menu {
    left: 0;
    max-width: none;
  }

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

  .dropdown-option svg {
    grid-row: 1 / span 2;
    color: var(--accent);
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

  .dropdown-sep {
    height: 1px;
    margin: 4px 6px;
    background: var(--line);
  }
</style>
