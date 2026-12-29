<script lang="ts">
  /* What a client's run has logged so far (Ultra's run log modal): read when it opens, every 2.5 s while it stays
     open and on Refresh. It follows the tail while the run goes, unless the user has scrolled up to read. */
  import { onMount, tick } from 'svelte';
  import Modal from './Modal.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { errorText, sendCommand } from '../../lib/api';
  import { closeLogModal, type LogTarget } from '../../lib/runs/log/runLog.svelte';
  import { levelClass, logClock, type LogLine } from '../../lib/runs/log/runLogLines';

  let { target }: { target: LogTarget } = $props();

  const REFRESH_MS = 2500;
  // how close to the bottom still counts as following the tail
  const TAIL_SLACK_PX = 40;

  // null until the first answer
  let lines = $state<LogLine[] | null>(null);
  let failure = $state('');
  let running = $state(false);
  let stateText = $state('idle');
  let box: HTMLDivElement;

  async function refresh(): Promise<void> {
    try {
      const result = await sendCommand(target.clientId, 'get_log', {});
      const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < TAIL_SLACK_PX;
      lines = (result.lines as LogLine[] | undefined) ?? [];
      running = Boolean(result.running);
      failure = '';
      stateText = running ? 'running' : 'idle';
      if (running && atBottom) {
        await tick();
        box.scrollTop = box.scrollHeight;
      }
    } catch (error) {
      failure = errorText(error);
      stateText = 'unreachable';
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), REFRESH_MS);
    return () => clearInterval(timer);
  });
</script>

<Modal id="logModal" titleId="logTitle" onclose={closeLogModal}>
  {#snippet head()}
    <h2 id="logTitle">Run log: {target.label}</h2>
    <span class="state-pill {running ? 'online' : 'offline'}" id="logState">{stateText}</span>
    <span class="spacer"></span>
    <button class="icon quiet" title="Refresh now" aria-label="Refresh the log" onclick={() => void refresh()}>&#8635;</button>
    <button class="icon quiet" aria-label="Close" onclick={closeLogModal}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div class="log-lines" id="logLines" tabindex="0" role="log" aria-live="polite" bind:this={box}>
      {#if failure}
        <div class="empty">Couldn't read the log: {failure}</div>
      {:else if lines === null}
        <SkeletonRows rows={4} />
      {:else}
        {#each lines as line, index (index)}
          <div class="log-line {levelClass(line.level)}">
            <span class="log-t">{logClock(line.t)}</span><span class="log-lvl">{line.level ?? ''}</span><span class="log-msg"
              >{line.msg ?? ''}</span
            >
          </div>
        {:else}
          <div class="empty">Nothing logged yet on this client.</div>
        {/each}
      {/if}
    </div>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={closeLogModal}>Close</button>
  {/snippet}
</Modal>
