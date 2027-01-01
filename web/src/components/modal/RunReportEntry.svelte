<script lang="ts">
  /* One finished step of the report: its game, account and mode, then what each task came to. */
  import Icon from '../icons/Icon.svelte';
  import { errorDetails, gameName, reportClock, statusText, type ReportEntry } from '../../lib/runs/report/runReport';

  let { entry, grouped = false }: { entry: ReportEntry; grouped?: boolean } = $props();
  let copyLabel = $state('Copy error');

  async function copyError(): Promise<void> {
    try {
      await navigator.clipboard.writeText([entry.error?.summary, details].filter(Boolean).join('\n'));
      copyLabel = 'Copied';
    } catch {
      copyLabel = 'Copy failed';
    }
  }

  const details = $derived(entry.error === null ? '' : errorDetails(entry.error));
</script>

<details class="entry" class:grouped open data-testid="report-entry">
  <summary>
    <span class="turn"><Icon glyph="chevron" size="16px" /></span>
    <span class="who">
      {#if !grouped}
        <span class="game">{gameName(entry.automaton)}</span>
        <span class="account">{entry.account}</span>
      {/if}
      <span class="mode"><strong>Step {entry.step}</strong> {entry.mode}</span>
    </span>
    <time>{reportClock(entry.finishedAt)}</time>
  </summary>
  {#if entry.header !== null}
    <div class="stage">
      <span class="stage-name">{entry.header.heading}</span>
      <span>{entry.header.subheading}</span>
      {#each entry.header.rows as row, index (index)}
        <span>{row.label} <b>{row.value}</b></span>
      {/each}
    </div>
  {/if}
  {#if entry.items.length > 0}
    <ul>
      {#each entry.items as item, index (index)}
        <li class={item.status}>
          <span class="status">{statusText(item.status)}</span>
          <span class="task">{item.name}</span>
          {#if item.detail}<span class="detail">{item.detail}</span>{/if}
        </li>
      {/each}
    </ul>
  {/if}
  {#if entry.error !== null}
    <div class="error">
      <p>{entry.error.summary}</p>
      <button onclick={copyError}>{copyLabel}</button>
      {#if details}
        <details>
          <summary>Error details</summary>
          <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
          <pre tabindex="0">{details}</pre>
        </details>
      {/if}
    </div>
  {/if}
</details>

<style>
  .entry {
    --indent: 24px;
    border-top: 1px solid var(--line);
    padding-bottom: 12px;
  }

  .entry:not([open]) {
    padding-bottom: 0;
  }

  .entry.grouped {
    border-top: 0;
    padding-bottom: 8px;
  }

  summary {
    cursor: pointer;
    border-radius: var(--radius);
  }

  summary:focus-visible,
  pre:focus-visible {
    outline: 2px solid var(--accent-line);
    outline-offset: 1px;
  }

  .entry > summary {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 12px 8px 8px 0;
    list-style: none;
  }

  .grouped > summary {
    padding: 4px 8px 4px 0;
  }

  .entry > summary::-webkit-details-marker {
    display: none;
  }

  @media (hover: hover) {
    .entry > summary:hover {
      background: var(--panel2);
    }
  }

  .turn {
    flex: none;
    display: flex;
    margin-top: 4px;
    color: var(--dim);
  }

  .entry[open] > summary .turn {
    transform: rotate(90deg);
  }

  .who {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    column-gap: 10px;
    overflow-wrap: anywhere;
  }

  .game {
    font-weight: 700;
  }

  .account {
    color: var(--dim);
  }

  .mode {
    flex-basis: 100%;
    font-size: 13px;
  }

  time,
  .stage,
  .status,
  .detail,
  .error summary {
    color: var(--dim);
    font-size: 13px;
  }

  time {
    flex: none;
    margin-top: 2px;
  }

  .stage {
    display: flex;
    flex-wrap: wrap;
    gap: 0 16px;
    padding: 0 8px 8px var(--indent);
    overflow-wrap: anywhere;
  }

  .stage-name,
  .stage b {
    color: var(--fg);
    font-weight: 600;
  }

  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: grid;
    grid-template-columns: 60px minmax(0, 36%) minmax(0, 1fr);
    align-items: baseline;
    gap: 0 12px;
    padding: 5px 8px 5px var(--indent);
    font-size: 14px;
    overflow-wrap: anywhere;
  }

  li:nth-child(even) {
    background: var(--panel2);
  }

  .status {
    font-weight: 600;
  }

  .done .status {
    color: var(--done);
  }

  .locked .status {
    color: var(--warn);
  }

  .failed .status,
  .failed .detail,
  .error p {
    color: var(--urgent);
  }

  .error button {
    font-size: 13px;
    margin-top: 8px;
  }

  .error {
    padding: 8px 8px 0 var(--indent);
  }

  .error p {
    margin: 0;
    font-size: 14px;
    font-weight: 600;
    overflow-wrap: anywhere;
  }

  .error summary {
    width: fit-content;
    margin-top: 4px;
  }

  pre {
    max-height: 240px;
    margin: 8px 0 0;
    padding: 10px 12px;
    overflow: auto;
    overscroll-behavior: contain;
    border: 1px solid var(--line2);
    border-radius: var(--radius);
    background: var(--panel2);
    font: 13px/1.5 ui-monospace, Consolas, monospace;
  }

  @container (max-width: 440px) {
    .entry {
      --indent: 8px;
    }

    li {
      grid-template-columns: 60px minmax(0, 1fr);
    }

    .detail {
      grid-column: 2;
    }
  }
</style>
