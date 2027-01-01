/* One player's connection to one client's stream (Ultra's js/video/player.js newPc, watchWebrtc, connectStream and
   closePc). Every close or reconnect bumps `seq`, so a handshake still awaiting can tell it was closed or replaced
   and drops its late answer instead of resurrecting the stream. */

import { errorText } from '../api';
import type { OfferReply, VideoApi } from './videoApi';
import { fpsFor, qualityFor } from './quality';

export interface VideoTarget {
  clientId: string;
  /** what the title and the offline notice call the client */
  label: string;
  automaton: string;
}

export interface SessionHooks {
  onState: (text: string) => void;
  /** each track as it arrives, the picture's and the sound's; null when the stream ends: the <video> lets go of them */
  onTrack: (track: MediaStreamTrack | null) => void;
  /** why there is no picture; comes after its onState. `dropped`: the connection itself was lost, so connecting again
      can bring it back */
  onProblem: (text: string, dropped: boolean) => void;
}

export interface SessionDeps {
  api: VideoApi;
  createPc: (config: RTCConfiguration) => RTCPeerConnection;
}

// don't wait forever for host-only gathering
const ICE_WAIT_MS = 2000;

function waitIce(pc: RTCPeerConnection): Promise<void> {
  return new Promise((resolve) => {
    if (pc.iceGatheringState === 'complete') {
      resolve();
      return;
    }
    const timer = setTimeout(resolve, ICE_WAIT_MS);
    pc.addEventListener('icegatheringstatechange', () => {
      if (pc.iceGatheringState === 'complete') {
        clearTimeout(timer);
        resolve();
      }
    });
  });
}

export class VideoSession {
  private seq = 0;
  private pc: RTCPeerConnection | null = null;
  private streamId: string | null = null;
  private target: VideoTarget | null = null;
  private ended = false;

  constructor(
    private readonly deps: SessionDeps,
    private readonly hooks: SessionHooks,
  ) {}

  /** Starts (or restarts) the stream; failures end up in the state text and onProblem, never thrown. */
  async connect(target: VideoTarget, fps: string, bitrate: string): Promise<void> {
    this.close();
    const seq = this.seq;
    this.target = target;
    this.ended = false;
    this.hooks.onState('connecting...');
    try {
      await this.handshake(target, fpsFor(fps), bitrate, seq);
    } catch (error) {
      if (seq !== this.seq) {
        return;
      }
      // the PC may already be streaming to a call that never came up
      this.close();
      this.hooks.onState('failed');
      this.hooks.onProblem(`Couldn't start the stream: ${errorText(error)}`, false);
    }
  }

  /** Closes the connection and tells the manager the stream is over. */
  close(): void {
    this.seq += 1;
    if (this.pc !== null) {
      try {
        this.pc.close();
      } catch {
        // already closed
      }
      this.pc = null;
    }
    if ((this.target !== null) && (this.streamId !== null)) {
      this.deps.api.stopStream(this.target.clientId, this.streamId);
    }
    this.streamId = null;
    this.hooks.onTrack(null);
  }

  /** The client list says the watched client dropped: said once, until the next connect. */
  endOffline(): void {
    if ((this.target === null) || this.ended) {
      return;
    }
    this.ended = true;
    this.close();
    this.hooks.onState('client went offline');
    this.hooks.onProblem(`${this.target.label} went offline.`, false);
  }

  /** The browser's stats for the current connection, null between connections. */
  stats(): Promise<RTCStatsReport | null> {
    return (this.pc === null) ? Promise.resolve(null) : this.pc.getStats();
  }

  private async iceServers(): Promise<RTCIceServer[]> {
    try {
      return await this.deps.api.fetchIceServers();
    } catch (error) {
      console.warn('ice_servers fetch failed, host candidates only:', error);
      return [];
    }
  }

  private newPc(iceServers: RTCIceServer[]): RTCPeerConnection {
    const pc = this.deps.createPc({ iceServers });
    this.pc = pc;
    pc.addTransceiver('video', { direction: 'recvonly' });
    // the PC's sound; a client from before it answers without, and only the picture comes
    pc.addTransceiver('audio', { direction: 'recvonly' });
    pc.ontrack = (event) => {
      this.hooks.onTrack(event.track);
    };
    pc.onconnectionstatechange = () => {
      if (this.pc !== pc) {
        return;
      }
      this.hooks.onState(pc.connectionState);
      if ((pc.connectionState === 'failed') || (pc.connectionState === 'disconnected')) {
        this.hooks.onProblem(`Stream ${pc.connectionState}.`, true);
      }
    };
    return pc;
  }

  private async handshake(target: VideoTarget, fps: number, bitrate: string, seq: number): Promise<void> {
    const iceServers = await this.iceServers();
    if (seq !== this.seq) {
      return;
    }
    const pc = this.newPc(iceServers);
    await pc.setLocalDescription(await pc.createOffer());
    await waitIce(pc);
    if (seq !== this.seq) {
      pc.close();
      return;
    }
    const quality = qualityFor(bitrate);
    const local = pc.localDescription;
    const reply = await this.deps.api.postOffer(target.clientId, {
      sdp: local?.sdp ?? '',
      type: local?.type ?? 'offer',
      automaton: target.automaton,
      fps,
      maxWidth: quality.maxWidth,
      maxBitrate: quality.maxBitrate,
    });
    if (seq !== this.seq) {
      this.discardLate(pc, target, reply);
      return;
    }
    this.streamId = reply.streamId;
    await pc.setRemoteDescription({ sdp: reply.sdp, type: reply.type });
  }

  // the manager and the agent started a stream nobody is going to watch: it frees a slot only when told
  private discardLate(pc: RTCPeerConnection, target: VideoTarget, reply: OfferReply): void {
    pc.close();
    this.deps.api.stopStream(target.clientId, reply.streamId);
  }
}
