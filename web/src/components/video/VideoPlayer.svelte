<script lang="ts">
  /* The live player (Ultra's video modal): the chrome OVERLAYS the picture instead of sitting in bars around it and
     auto-hides while the pointer is idle, so a stream you are only watching is edge to edge. Fullscreen targets the
     shell so the overlay comes with it. FPS and Quality are per-stream picks; changing either reconnects, and both
     are remembered per device. */
  import { onMount, untrack } from 'svelte';
  import SoundButton from './SoundButton.svelte';
  import StreamStats from './StreamStats.svelte';
  import { focusFirst, restoreFocus, trapTab } from '../../lib/dialogs/focusTrap';
  import { live } from '../../lib/dashboard/live.svelte';
  import { isCovered, modalClosed, modalOpened } from '../../lib/dialogs/modalCover.svelte';
  import { registerDialog } from '../../lib/dialogs/modalStack';
  import { storageGet, storageSet } from '../../lib/storage';
  import { videoApi } from '../../lib/video/videoApi';
  import { createChromeIdle } from '../../lib/video/chromeIdle';
  import { closePlayer, toggleFullscreen } from '../../lib/video/player.svelte';
  import {
    BITRATE_CHOICES,
    BITRATE_KEY,
    DEFAULT_BITRATE,
    DEFAULT_FPS,
    FPS_CHOICES,
    FPS_KEY,
    fpsFor,
    qualityFor,
    savedPick,
    STATS_KEY,
  } from '../../lib/video/quality';
  import { VideoSession, type VideoTarget } from '../../lib/video/session';
  import { stateLabel } from '../../lib/video/stateLabel';

  let { target }: { target: VideoTarget } = $props();

  const PLAYER_LAYER = 30;

  let shellEl: HTMLDivElement;
  let chromeEl: HTMLDivElement;
  // state: SoundButton gets it as a prop, and it is bound after that prop is first read
  let videoEl = $state<HTMLVideoElement>() as HTMLVideoElement;
  let stateText = $state('');
  /** why there is no picture, over the picture */
  let streamProblem = $state('');
  /** the stream was lost and has not come back: Reconnect is offered */
  let dropped = $state(false);
  /** what Reconnect is trying to fix, still shown while it tries */
  let retrying = $state('');
  /** why the last button failed, beside the buttons */
  let buttonProblem = $state('');
  let idle = $state(false);
  let fps = $state(savedPick(FPS_KEY, FPS_CHOICES, DEFAULT_FPS));
  let bitrate = $state(savedPick(BITRATE_KEY, BITRATE_CHOICES, DEFAULT_BITRATE));
  let showStats = $state(storageGet(STATS_KEY) === '1');
  let hasAudio = $state(false);
  let modalId = $state(0);

  const watched = untrack(() => target);
  const chrome = createChromeIdle(
    (value) => (idle = value),
    () => chromeEl.matches(':hover'),
  );
  const session = new VideoSession(
    { api: videoApi, createPc: (config) => new RTCPeerConnection(config) },
    {
      onState: (text) => {
        stateText = text;
        streamProblem = '';
        if (text === 'connected') {
          dropped = false;
        }
      },
      onTrack: (track) => {
        if (track === null) {
          videoEl.pause();
          videoEl.srcObject = null;
          hasAudio = false;
          return;
        }
        // the picture and the sound arrive one at a time: both go into the one stream the <video> plays
        const media = (videoEl.srcObject instanceof MediaStream) ? videoEl.srcObject : new MediaStream();
        media.addTrack(track);
        videoEl.srcObject = media;
        if (track.kind === 'audio') {
          hasAudio = true;
        }
        videoEl.play().catch(() => {});
      },
      onProblem: (text, lost) => {
        streamProblem = text;
        dropped = dropped || lost;
      },
    },
  );

  const online = $derived(live.clients.some((client) => (client.clientId === watched.clientId) && client.online));
  const stateShown = $derived(stateLabel(stateText));
  const problemShown = $derived(streamProblem || retrying);
  const title = $derived(`${watched.label}${watched.automaton ? `: ${watched.automaton}` : ''}`);

  function connect(): Promise<void> {
    return session.connect(watched, fps, bitrate);
  }

  async function reconnect(): Promise<void> {
    retrying = streamProblem;
    // the button is disabled while it tries, and focus would fall out of the player with it
    shellEl.focus();
    await connect();
    retrying = '';
  }

  function pickFps(value: string): void {
    fps = value;
    storageSet(FPS_KEY, value);
    void connect();
  }

  function pickBitrate(value: string): void {
    bitrate = value;
    storageSet(BITRATE_KEY, value);
    void connect();
  }

  function toggleStats(): void {
    showStats = !showStats;
    storageSet(STATS_KEY, showStats ? '1' : '0');
  }

  function fullscreen(): void {
    buttonProblem = '';
    toggleFullscreen(shellEl, (text) => (buttonProblem = text));
  }

  // "f" toggles fullscreen while watching, like every other video player
  function onKeydown(event: KeyboardEvent): void {
    const tag = (event.target as HTMLElement | null)?.tagName ?? '';
    if (((event.key === 'f') || (event.key === 'F')) && !/^(INPUT|SELECT|TEXTAREA)$/.test(tag)) {
      fullscreen();
    }
  }

  // the client list tells the player its client dropped
  $effect(() => {
    const client = live.clients.find((candidate) => candidate.clientId === watched.clientId);
    if ((client === undefined) || !client.online) {
      untrack(() => {
        dropped = false;
        session.endOffline();
      });
    }
  });

  onMount(() => {
    const previous = document.activeElement;
    const unregister = registerDialog(PLAYER_LAYER, closePlayer);
    const own = modalOpened(PLAYER_LAYER);
    modalId = own;
    const focusTimer = setTimeout(() => focusFirst(shellEl), 30);
    chrome.wake();
    void connect();
    return () => {
      clearTimeout(focusTimer);
      unregister();
      modalClosed(own);
      chrome.stop();
      session.close();
      if (document.fullscreenElement !== null) {
        void document.exitFullscreen().catch(() => {});
      }
      restoreFocus(previous);
    };
  });
</script>

<svelte:document onkeydown={onKeydown} />

<div class="modal-backdrop" id="videoModal" style:z-index={PLAYER_LAYER} role="presentation">
  <div
    class="video-shell"
    class:covered={isCovered(modalId)}
    class:idle
    id="videoShell"
    role="dialog"
    aria-modal="true"
    aria-labelledby="videoTitle"
    tabindex="-1"
    bind:this={shellEl}
    onmousemove={chrome.wake}
    onmousedown={chrome.wake}
    ontouchstart={chrome.wake}
    onkeydown={(event) => {
      chrome.wake();
      trapTab(event, shellEl);
    }}
  >
    <div class="video-stage" role="presentation" ondblclick={fullscreen}>
      <video id="videoEl" playsinline muted autoplay bind:this={videoEl}></video>
    </div>
    <!-- outside the stage: a double click on Reconnect must not toggle fullscreen -->
    {#if problemShown}
      <div class="video-problem">
        <p role="alert">{problemShown}</p>
        {#if dropped && online && live.reachable}
          <button id="videoReconnect" disabled={retrying !== ''} onclick={() => void reconnect()}>
            {retrying ? 'Reconnecting...' : 'Reconnect'}
          </button>
        {/if}
      </div>
    {/if}
    {#if showStats}
      <StreamStats read={() => session.stats()} fps={fpsFor(fps)} ceiling={qualityFor(bitrate).maxBitrate} />
    {/if}
    <div class="video-chrome" class:idle id="videoChrome" bind:this={chromeEl}>
      <div class="video-top">
        <strong id="videoTitle">{title}</strong>
        <span class="state {stateShown.tone}" id="videoState">{stateShown.text}</span>
        <span class="spacer"></span>
        <button class="vbtn" id="videoClose" aria-label="Close the player" title="Close (Esc)" onclick={closePlayer}>&times;</button>
      </div>
      <div class="video-bottom">
        <label
          >FPS
          <select id="videoFps" value={fps} onchange={(event) => pickFps(event.currentTarget.value)}>
            {#each FPS_CHOICES as choice (choice.value)}
              <option value={choice.value}>{choice.label}</option>
            {/each}
          </select>
        </label>
        <label class="video-quality"
          >Quality
          <select id="videoStreamQuality" value={bitrate} onchange={(event) => pickBitrate(event.currentTarget.value)}>
            {#each BITRATE_CHOICES as choice (choice.value)}
              <option value={choice.value}>{choice.label}</option>
            {/each}
          </select>
        </label>
        <span class="spacer"></span>
        {#if buttonProblem}<span class="video-button-problem" role="alert">{buttonProblem}</span>{/if}
        <!-- one group: on a narrow screen the picks shrink, the buttons never do -->
        <span class="video-buttons">
          <SoundButton video={videoEl} {hasAudio} target={watched} onproblem={(text) => (buttonProblem = text)} />
          <button
            class="vbtn"
            class:on={showStats}
            id="videoStats"
            title="Stream stats"
            aria-label="Stream stats"
            aria-pressed={showStats}
            onclick={toggleStats}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
              ><path d="M3 3v18h18" /><path d="M7 15l4-5 3 3 5-7" /></svg
            >
          </button>
          <button class="vbtn" id="videoFull" title="Fullscreen (f)" onclick={fullscreen}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
              ><path d="M8 3H5a2 2 0 0 0-2 2v3M16 3h3a2 2 0 0 1 2 2v3M8 21H5a2 2 0 0 1-2-2v-3M16 21h3a2 2 0 0 0 2-2v-3" /></svg
            >
          </button>
        </span>
      </div>
    </div>
  </div>
</div>
