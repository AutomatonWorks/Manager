import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { IceServer, OfferBody, OfferReply, VideoApi } from './videoApi';
import { BITRATE_CHOICES, BITRATE_KEY, DEFAULT_BITRATE, DEFAULT_FPS, FPS_CHOICES, FPS_KEY, fpsFor, qualityFor, savedPick } from './quality';
import { storageSet } from '../storage';
import { VideoSession, type VideoTarget } from './session';

const TARGET: VideoTarget = { clientId: 'pc-1', label: 'Gaming PC', automaton: 'zzz' };

function memoryStorage(): Storage {
  const data = new Map<string, string>();
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key: string) => data.get(key) ?? null,
    key: (index: number) => [...data.keys()][index] ?? null,
    removeItem: (key: string) => void data.delete(key),
    setItem: (key: string, value: string) => void data.set(key, value),
  };
}

describe('bitrate mapping', () => {
  it("maps Ultra's WebRTC column", () => {
    expect(qualityFor('saver')).toEqual({ maxWidth: 640, maxBitrate: 1_500_000 });
    expect(qualityFor('normal')).toEqual({ maxWidth: 960, maxBitrate: 8_000_000 });
    expect(qualityFor('high')).toEqual({ maxWidth: 1280, maxBitrate: 50_000_000 });
  });

  it('falls back to Normal for an unknown pick', () => {
    expect(qualityFor('ultra')).toEqual(qualityFor('normal'));
  });

  it('reads fps as a number, 30 when it is not one', () => {
    expect(fpsFor('90')).toBe(90);
    expect(fpsFor('abc')).toBe(30);
  });
});

describe('preference persistence', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', memoryStorage());
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('restores a valid saved value', () => {
    storageSet(FPS_KEY, '60');
    storageSet(BITRATE_KEY, 'high');
    expect(savedPick(FPS_KEY, FPS_CHOICES, DEFAULT_FPS)).toBe('60');
    expect(savedPick(BITRATE_KEY, BITRATE_CHOICES, DEFAULT_BITRATE)).toBe('high');
  });

  it('ignores a saved value that is not a choice', () => {
    storageSet(FPS_KEY, '144');
    storageSet(BITRATE_KEY, 'insane');
    expect(savedPick(FPS_KEY, FPS_CHOICES, DEFAULT_FPS)).toBe('30');
    expect(savedPick(BITRATE_KEY, BITRATE_CHOICES, DEFAULT_BITRATE)).toBe('normal');
  });

  it('uses the default when nothing is saved', () => {
    expect(savedPick(FPS_KEY, FPS_CHOICES, DEFAULT_FPS)).toBe('30');
  });
});

class FakePc {
  iceGatheringState = 'complete';
  localDescription = { sdp: 'offer-sdp', type: 'offer' };
  closed = false;
  remote: unknown = null;
  connectionState = 'new';
  ontrack: unknown = null;
  onconnectionstatechange: (() => void) | null = null;
  addTransceiver = vi.fn();
  addEventListener = vi.fn();
  createOffer = async (): Promise<unknown> => ({ sdp: 'offer-sdp', type: 'offer' });
  setLocalDescription = async (): Promise<void> => {};
  setRemoteDescription = async (description: unknown): Promise<void> => {
    this.remote = description;
  };
  close(): void {
    this.closed = true;
  }
}

interface Rig {
  session: VideoSession;
  pcs: FakePc[];
  offers: OfferBody[];
  stops: string[];
  problems: string[];
  /** whether each problem was a lost connection */
  drops: boolean[];
  states: string[];
  answer: (reply: OfferReply) => void;
}

function rig(deferAnswer: boolean): Rig {
  const pcs: FakePc[] = [];
  const offers: OfferBody[] = [];
  const stops: string[] = [];
  const problems: string[] = [];
  const drops: boolean[] = [];
  const states: string[] = [];
  let release: (reply: OfferReply) => void = () => {};
  const api: VideoApi = {
    fetchIceServers: async (): Promise<IceServer[]> => [],
    postOffer: (_clientId, body) => {
      offers.push(body);
      if (!deferAnswer) {
        return Promise.resolve({ streamId: `s${offers.length}`, sdp: 'answer-sdp', type: 'answer', iceServers: [] });
      }
      return new Promise<OfferReply>((resolve) => {
        release = resolve;
      });
    },
    stopStream: (_clientId, streamId) => void stops.push(streamId),
  };
  const session = new VideoSession(
    {
      api,
      createPc: () => {
        const pc = new FakePc();
        pcs.push(pc);
        return pc as unknown as RTCPeerConnection;
      },
    },
    {
      onState: (text) => void states.push(text),
      onTrack: () => {},
      onProblem: (text, dropped) => {
        problems.push(text);
        drops.push(dropped);
      },
    },
  );
  return { session, pcs, offers, stops, problems, drops, states, answer: (reply) => release(reply) };
}

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 0));
}

describe('VideoSession', () => {
  it('asks the PC for the picture and the sound, receiving only', async () => {
    const r = rig(false);
    await r.session.connect(TARGET, '30', 'normal');
    expect(r.pcs[0].addTransceiver.mock.calls).toEqual([
      ['video', { direction: 'recvonly' }],
      ['audio', { direction: 'recvonly' }],
    ]);
  });

  it('sends fps and the bitrate mapping with the offer', async () => {
    const r = rig(false);
    await r.session.connect(TARGET, '60', 'high');
    expect(r.offers).toEqual([{ sdp: 'offer-sdp', type: 'offer', automaton: 'zzz', fps: 60, maxWidth: 1280, maxBitrate: 50_000_000 }]);
    expect(r.pcs[0].remote).toEqual({ sdp: 'answer-sdp', type: 'answer' });
  });

  it('sends DELETE for the stream id on close', async () => {
    const r = rig(false);
    await r.session.connect(TARGET, '30', 'normal');
    r.session.close();
    expect(r.stops).toEqual(['s1']);
    expect(r.pcs[0].closed).toBe(true);
    r.session.close();
    expect(r.stops).toEqual(['s1']);
  });

  it('sends DELETE for the old stream when it reconnects', async () => {
    const r = rig(false);
    await r.session.connect(TARGET, '30', 'normal');
    await r.session.connect(TARGET, '15', 'normal');
    expect(r.stops).toEqual(['s1']);
    expect(r.pcs[0].closed).toBe(true);
  });

  it('discards a late answer when closed during the handshake, closing that pc', async () => {
    const r = rig(true);
    const pending = r.session.connect(TARGET, '30', 'normal');
    await settle();
    r.session.close();
    r.answer({ streamId: 'late', sdp: 'answer-sdp', type: 'answer', iceServers: [] });
    await pending;
    expect(r.pcs[0].closed).toBe(true);
    expect(r.pcs[0].remote).toBeNull();
    expect(r.stops).toEqual(['late']);
    expect(r.problems).toEqual([]);
  });

  it('shows the error from a failed offer', async () => {
    const r = rig(false);
    const failing = new VideoSession(
      {
        api: { fetchIceServers: async () => [], postOffer: () => Promise.reject(new Error('client not connected')), stopStream: () => {} },
        createPc: () => new FakePc() as unknown as RTCPeerConnection,
      },
      { onState: (text) => void r.states.push(text), onTrack: () => {}, onProblem: (text) => void r.problems.push(text) },
    );
    await failing.connect(TARGET, '30', 'normal');
    expect(r.problems).toEqual(["Couldn't start the stream: client not connected"]);
    expect(r.states.at(-1)).toBe('failed');
  });

  it('frees the stream when its answer cannot be applied', async () => {
    const r = rig(true);
    const failing = r.session.connect(TARGET, '30', 'normal');
    await settle();
    r.pcs[0].setRemoteDescription = () => Promise.reject(new Error('bad answer'));
    r.answer({ streamId: 's1', sdp: 'answer-sdp', type: 'answer', iceServers: [] });
    await failing;
    expect(r.stops).toEqual(['s1']);
    expect(r.pcs[0].closed).toBe(true);
    expect(r.states.at(-1)).toBe('failed');
    expect(r.problems).toEqual(["Couldn't start the stream: bad answer"]);
    expect(r.drops).toEqual([false]);
  });

  it('ends the stream once with the offline notice', async () => {
    const r = rig(false);
    await r.session.connect(TARGET, '30', 'normal');
    r.session.endOffline();
    r.session.endOffline();
    expect(r.problems).toEqual(['Gaming PC went offline.']);
    expect(r.drops).toEqual([false]);
    expect(r.states.at(-1)).toBe('client went offline');
    expect(r.stops).toEqual(['s1']);
  });

  it('reports a failed or disconnected peer connection', async () => {
    const r = rig(false);
    await r.session.connect(TARGET, '30', 'normal');
    const pc = r.pcs[0];
    pc.connectionState = 'disconnected';
    pc.onconnectionstatechange?.();
    pc.connectionState = 'failed';
    pc.onconnectionstatechange?.();
    expect(r.problems).toEqual(['Stream disconnected.', 'Stream failed.']);
    expect(r.drops).toEqual([true, true]);
  });
});
