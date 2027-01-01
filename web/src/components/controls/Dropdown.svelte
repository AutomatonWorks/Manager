<script lang="ts">
  /* A labelled dropdown whose options carry a description and a count, which a native <select> cannot style (the
     Game notes Account filter). The button opens a listbox: Up/Down/Home/End move, Enter picks, Escape and a click
     outside close it, and focus goes back to the button. */
  import { tick } from 'svelte';
  import { allAccountsCheck, includesAccount, partialLabel, toggleAccount, type CheckState } from '../../lib/accountFilter';
  import { moveHighlight, type DropdownOption } from '../../lib/dialogs/dropdown';
  import { placeMenu, scrollToRow, type MenuPlacement } from '../../lib/dialogs/menuPlacement';
  import { pop } from '../../lib/motion/transitions';
  import DropdownRow from './DropdownRow.svelte';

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
  let byKeyboard = $state(false);
  let placement = $state<MenuPlacement>({ above: false, maxHeight: null });
  let lastPointer = { x: -1, y: -1 };
  let root: HTMLDivElement;
  let button: HTMLButtonElement;
  let list = $state<HTMLUListElement>();
  let pinned = $state<HTMLLIElement>();

  const ids = $derived(options.map((option) => option.id).filter(Boolean));
  const checked = $derived(ids.filter((id) => includesAccount(value, id)));
  const selected = $derived.by((): DropdownOption | undefined => {
    if (!multipleAccounts || (checked.length === ids.length)) {
      return multipleAccounts ? options[0] : (options.find((option) => option.id === value) ?? options[0]);
    }
    if (checked.length === 1) {
      return options.find((option) => option.id === checked[0]);
    }
    return { id: value, label: checked.length ? partialLabel(checked.length, ids.length) : 'No accounts' };
  });

  function isSelected(id: string): boolean {
    if (!multipleAccounts) {
      return id === value;
    }
    return (id === '') ? (checked.length === ids.length) : checked.includes(id);
  }

  function checkOf(id: string): CheckState | null {
    if (!multipleAccounts) {
      return null;
    }
    if (id === '') {
      return allAccountsCheck(checked.length, ids.length);
    }
    return checked.includes(id) ? 'all' : 'none';
  }

  function place(): void {
    if (!open || !multipleAccounts || !list) {
      return;
    }
    const borders = list.offsetHeight - list.clientHeight;
    placement = placeMenu(button.getBoundingClientRect(), window.innerHeight, list.scrollHeight + borders);
  }

  // offsets, not boxes on screen: the menu is still growing when it opens
  function revealHighlight(): void {
    const row = document.getElementById(`${uid}-opt-${highlight}`);
    if (!list || !pinned || !row) {
      return;
    }
    list.scrollTop = (highlight === 0) ? 0 : scrollToRow(
      { top: row.offsetTop, height: row.offsetHeight },
      { scrollTop: list.scrollTop, height: list.clientHeight, pinned: pinned.offsetHeight },
    );
  }

  async function show(keyboard: boolean): Promise<void> {
    byKeyboard = keyboard;
    highlight = Math.max(0, options.findIndex((option) => option.id === value));
    open = true;
    await tick();
    place();
    await tick();
    revealHighlight();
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
      void show(true);
    }
  }

  function onListKey(event: KeyboardEvent): void {
    const next = moveHighlight(event.key, highlight, options.length);
    if (next !== null) {
      event.preventDefault();
      highlight = next;
      byKeyboard = true;
      revealHighlight();
      return;
    }
    if ((event.key === 'Enter') || (event.key === ' ')) {
      event.preventDefault();
      byKeyboard = true;
      pick(highlight);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      hide(true);
    } else if (event.key === 'Tab') {
      hide(false);
    }
  }

  // a list scrolled by the keyboard can send a move for a pointer that stayed still
  function onRowHover(event: PointerEvent, index: number): void {
    if ((event.clientX === lastPointer.x) && (event.clientY === lastPointer.y)) {
      return;
    }
    lastPointer = { x: event.clientX, y: event.clientY };
    highlight = index;
    byKeyboard = false;
  }

  function onWindowDown(event: PointerEvent): void {
    if (open && !root.contains(event.target as Node)) {
      hide(false);
    }
  }
</script>

<svelte:window onpointerdown={onWindowDown} onresize={place} onscroll={place} />

{#snippet row(option: DropdownOption, index: number)}
  <DropdownRow
    id={`${uid}-opt-${index}`}
    {option}
    selected={isSelected(option.id)}
    highlighted={index === highlight}
    outlined={multipleAccounts && byKeyboard && (index === highlight)}
    check={checkOf(option.id)}
    onhover={(event) => onRowHover(event, index)}
    onpick={() => pick(index)}
    onkey={onListKey}
  />
  {#if option.separator}<li class="dropdown-sep" role="separator"></li>{/if}
{/snippet}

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
    onclick={(event) => (open ? hide(true) : void show(event.detail === 0))}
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
        {#if ids.length > 2}
          <span class="account-row measure" aria-hidden="true">
            <span class="dropdown-value" data-text={partialLabel(ids.length - 1, ids.length)}></span>
          </span>
        {/if}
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
      class:accounts={multipleAccounts}
      class:above={placement.above}
      class:scrolls={placement.maxHeight !== null}
      style:max-height={(placement.maxHeight === null) ? null : `${placement.maxHeight}px`}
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
      {#if multipleAccounts}
        <!-- sticky inside the list: a scroller of its own would be a Tab stop in Chrome -->
        <li class="dropdown-pinned" role="presentation" bind:this={pinned}>
          <ul role="presentation">{@render row(options[0], 0)}</ul>
        </li>
        {#each options.slice(1) as option, index (option.id)}
          {@render row(option, index + 1)}
        {/each}
      {:else}
        {#each options as option, index (option.id)}
          {@render row(option, index)}
        {/each}
      {/if}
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
    font-size: 14px;
    font-weight: 700;
    color: var(--heading);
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

  .dropdown-menu.accounts {
    padding-top: 0;
  }

  .dropdown-menu.above {
    top: auto;
    bottom: calc(100% + 4px);
    transform-origin: bottom right;
  }

  .dropdown-menu.scrolls {
    overflow-y: scroll;
    overscroll-behavior: contain;
  }

  /* flow-root keeps the rule's margin inside, so no row shows through under it */
  .dropdown-pinned {
    display: flow-root;
    position: sticky;
    top: 0;
    z-index: 1;
    padding-top: 4px;
    background: var(--panel);
  }

  .dropdown-pinned ul {
    display: flow-root;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .dropdown-sep {
    height: 1px;
    margin: 4px 6px;
    background: var(--line);
  }
</style>
