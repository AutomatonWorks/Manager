<script lang="ts">
  /* What a client's run has logged so far (Ultra's run log modal): read when it opens, every 2.5 s while it stays
     open and on Refresh. It follows the tail while the run goes, unless the user has scrolled up to read. */
  import { onMount, tick } from 'svelte';
  import Modal from './Modal.svelte';
  import Icon from '../icons/Icon.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { errorText, refusalText, sendCommand } from '../../lib/api';
  import { closeLogModal, type LogTarget } from '../../lib/runs/log/runLog.svelte';
  import { levelClass, logClock, type LogLine } from '../../lib/runs/log/runLogLines';

  let { target }: { target: LogTarget } = $props();

  const REFRESH_MS = 2500;
  // how close to the bottom still counts as following the tail
  const TAIL_SLACK_PX = 40;

  // null until the first answer
  let lines = $state<LogLine[] | null>(null);
  let failure = $state('');
  let stateText = $state<'loading' | 'running' | 'idle' | 'unreachable'>('loading');
  let refreshing = $state(false);
  let box: HTMLDivElement;

  async function refresh(): Promise<void> {
    if (refreshing) {
      return;
    }
    refreshing = true;
    try {
      const result = await sendCommand(target.clientId, 'get_log', {});
      if (result.ok === false) {
        throw new Error(refusalText(result));
      }
      const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < TAIL_SLACK_PX;
      lines = (result.lines as LogLine[] | undefined) ?? [];
      failure = '';
      stateText = result.running ? 'running' : 'idle';
      if (result.running && atBottom) {
        await tick();
        box.scrollTop = box.scrollHeight;
      }
    } catch (error) {
      failure = errorText(error);
      stateText = 'unreachable';
    } finally {
      refreshing = false;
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
    <span class="state-pill" class:online={stateText === 'running'} class:offline={stateText === 'idle' || stateText === 'loading'}
      class:unreachable={stateText === 'unreachable'} id="logState">{stateText}</span>
    <span class="spacer"></span>
    <button class="icon quiet" title="Refresh now" aria-label="Refresh the log" disabled={refreshing} onclick={() => void refresh()}>
      <Icon glyph="refresh" size="17px" />
    </button>
    <button class="icon quiet" aria-label="Close" onclick={closeLogModal}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if stateText === 'unreachable'}
      <div class="log-failure" role="status">
        Couldn't read the log: {failure}
        <div>{lines?.length ? 'Showing the last received entries. ' : ''}Retrying automatically...</div>
      </div>
    {/if}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div class="log-lines" id="logLines" tabindex="0" role="log" aria-live="polite" bind:this={box}>
      {#if lines?.length}
        {#each lines as line, index (index)}
          <div class="log-line {levelClass(line.level)}">
            <span class="log-t">{logClock(line.t)}</span><span class="log-lvl">{line.level ?? ''}</span><span class="log-msg"
              >{line.msg ?? ''}</span
            >
          </div>
        {/each}
      {:else if stateText === 'loading'}
        <SkeletonRows rows={4} />
      {:else if stateText !== 'unreachable'}
        <div class="empty">Nothing logged yet on this client.</div>
      {/if}
    </div>
  </div>
</Modal>
