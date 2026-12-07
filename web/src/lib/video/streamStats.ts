/* The numbers behind the player's stats panel, read from the browser's own WebRTC stats (getStats). Every counter
   there is cumulative for the connection, so a figure per second is the difference between two samples; a reconnect
   (a new FPS or Bitrate pick) starts the counters over. */

export type Route = 'lan' | 'internet' | 'relay';

/** The sound's counters, when the stream has it. */
export interface AudioCounters {
  bytes: number;
  packetsLost: number;
  packetsReceived: number;
}

/** One getStats() read, reduced to what the panel shows. */
export interface StatsSample {
  /** ms, on the same clock for every sample */
  at: number;
  /** the inbound stream's id: a different one means a new connection */
  stream: string;
  bytes: number;
  /** everything the connection received, headers and retransmissions included */
  transportBytes: number;
  framesDecoded: number;
  framesDropped: number;
  packetsLost: number;
  packetsReceived: number;
  bufferDelay: number;
  bufferEmitted: number;
  /** null when the browser does not report it, and it is worked out from framesDecoded */
  fps: number | null;
  width: number;
  height: number;
  codec: string;
  /** null when the browser keeps the decoder to itself */
  hardware: boolean | null;
  rttMs: number | null;
  route: Route | null;
  audio: AudioCounters | null;
}

export interface StreamFigures {
  /** a connection's first sample: its rates read 0, they have nothing to compare with yet */
  fresh: boolean;
  /** bits per second */
  bitrate: number;
  fps: number;
  /** dropped frames per second */
  dropped: number;
  droppedTotal: number;
  lossPercent: number;
  /** how far behind live the picture plays, null before the first frame */
  bufferMs: number | null;
  usedBytes: number;
  rttMs: number | null;
  width: number;
  height: number;
  codec: string;
  hardware: boolean | null;
  route: Route | null;
  /** bits per second and loss of the sound, null when the stream has none */
  audio: { bitrate: number; lossPercent: number } | null;
}

type Entry = Record<string, unknown> & { id: string; type: string };

function num(entry: Entry | undefined, key: string): number {
  const value = entry?.[key];
  return (typeof value === 'number') ? value : 0;
}

function lossPercent(lost: number, received: number): number {
  const packets = lost + received;
  return (packets > 0) ? ((lost / packets) * 100) : 0;
}

function audioCounters(entries: Entry[]): AudioCounters | null {
  const inbound = entries.find((entry) => (entry.type === 'inbound-rtp') && (entry.kind === 'audio'));
  if (inbound === undefined) {
    return null;
  }
  return { bytes: num(inbound, 'bytesReceived'), packetsLost: num(inbound, 'packetsLost'), packetsReceived: num(inbound, 'packetsReceived') };
}

function selectedPair(entries: Entry[], byId: Map<string, Entry>): Entry | undefined {
  const transport = entries.find((entry) => entry.type === 'transport');
  const chosen = byId.get(String(transport?.selectedCandidatePairId));
  return chosen ?? entries.find((entry) => (entry.type === 'candidate-pair') && (entry.nominated === true) && (entry.state === 'succeeded'));
}

function routeOf(pair: Entry | undefined, byId: Map<string, Entry>): Route | null {
  if (pair === undefined) {
    return null;
  }
  const local = byId.get(String(pair.localCandidateId));
  const remote = byId.get(String(pair.remoteCandidateId));
  if ((local?.candidateType === 'relay') || (remote?.candidateType === 'relay')) {
    return 'relay';
  }
  return (remote?.candidateType === 'host') ? 'lan' : 'internet';
}

/** null until the video stream exists in the report. */
export function readSample(report: RTCStatsReport, at: number): StatsSample | null {
  const entries: Entry[] = [];
  report.forEach((entry: Entry) => entries.push(entry));
  const byId = new Map(entries.map((entry) => [entry.id, entry]));
  const inbound = entries.find((entry) => (entry.type === 'inbound-rtp') && (entry.kind === 'video'));
  if (inbound === undefined) {
    return null;
  }
  const transport = entries.find((entry) => entry.type === 'transport');
  const pair = selectedPair(entries, byId);
  const mime = String(byId.get(String(inbound.codecId))?.mimeType ?? '');
  const rtt = pair?.currentRoundTripTime;
  return {
    at,
    stream: inbound.id,
    bytes: num(inbound, 'bytesReceived'),
    transportBytes: (transport !== undefined) ? num(transport, 'bytesReceived') : num(inbound, 'bytesReceived'),
    framesDecoded: num(inbound, 'framesDecoded'),
    framesDropped: num(inbound, 'framesDropped'),
    packetsLost: num(inbound, 'packetsLost'),
    packetsReceived: num(inbound, 'packetsReceived'),
    bufferDelay: num(inbound, 'jitterBufferDelay'),
    bufferEmitted: num(inbound, 'jitterBufferEmittedCount'),
    fps: (typeof inbound.framesPerSecond === 'number') ? inbound.framesPerSecond : null,
    width: num(inbound, 'frameWidth'),
    height: num(inbound, 'frameHeight'),
    codec: mime.replace(/^video\//i, ''),
    hardware: (typeof inbound.powerEfficientDecoder === 'boolean') ? inbound.powerEfficientDecoder : null,
    rttMs: (typeof rtt === 'number') ? rtt * 1000 : null,
    route: routeOf(pair, byId),
    audio: audioCounters(entries),
  };
}

function bufferMs(previous: StatsSample | null, now: StatsSample): number | null {
  const emitted = now.bufferEmitted - (previous?.bufferEmitted ?? 0);
  if (emitted > 0) {
    return ((now.bufferDelay - (previous?.bufferDelay ?? 0)) / emitted) * 1000;
  }
  return (now.bufferEmitted > 0) ? ((now.bufferDelay / now.bufferEmitted) * 1000) : null;
}

/** The panel's figures from the latest sample and the one before it; rates read 0 on a connection's first sample. */
export function streamFigures(previous: StatsSample | null, now: StatsSample): StreamFigures {
  const base = ((previous !== null) && (previous.stream === now.stream) && (now.bytes >= previous.bytes)) ? previous : null;
  const seconds = (base !== null) ? ((now.at - base.at) / 1000) : 0;
  const perSecond = (current: number, before: number): number => ((seconds > 0) ? Math.max(0, (current - before) / seconds) : 0);
  const audio = (now.audio === null)
    ? null
    : {
        bitrate: perSecond(now.audio.bytes, base?.audio?.bytes ?? now.audio.bytes) * 8,
        lossPercent: lossPercent(now.audio.packetsLost, now.audio.packetsReceived),
      };
  return {
    fresh: base === null,
    bitrate: perSecond(now.bytes, base?.bytes ?? now.bytes) * 8,
    fps: now.fps ?? perSecond(now.framesDecoded, base?.framesDecoded ?? now.framesDecoded),
    dropped: perSecond(now.framesDropped, base?.framesDropped ?? now.framesDropped),
    droppedTotal: now.framesDropped,
    lossPercent: lossPercent(now.packetsLost, now.packetsReceived),
    bufferMs: bufferMs(base, now),
    usedBytes: now.transportBytes,
    rttMs: now.rttMs,
    width: now.width,
    height: now.height,
    codec: now.codec,
    hardware: now.hardware,
    route: now.route,
    audio,
  };
}
