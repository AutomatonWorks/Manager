import { describe, expect, it } from 'vitest';
import { graphMax, HISTORY, keepLast } from './statsHistory';
import { audioLine, dataSize, linkLine, mbps, pictureLine, routeText } from './statsText';
import { readSample, streamFigures, type StatsSample } from './streamStats';

type Entry = Record<string, unknown>;

interface ReportParts {
  inbound?: Entry;
  transport?: Entry | null;
  pair?: Entry;
  local?: string;
  remote?: string;
  /** the sound's inbound entry; none when absent */
  audio?: Entry;
}

const INBOUND: Entry = {
  id: 'IT01V1',
  type: 'inbound-rtp',
  kind: 'video',
  codecId: 'CIT01_102',
  bytesReceived: 1_000_000,
  framesDecoded: 600,
  framesDropped: 3,
  packetsLost: 1,
  packetsReceived: 999,
  jitterBufferDelay: 3.8,
  jitterBufferEmittedCount: 100,
  framesPerSecond: 59,
  frameWidth: 960,
  frameHeight: 540,
  powerEfficientDecoder: true,
};

/** A getStats() report as Chrome shapes it: a map of id to entry. */
function report(parts: ReportParts = {}): RTCStatsReport {
  const entries: Entry[] = [
    { ...INBOUND, ...parts.inbound },
    { id: 'CIT01_102', type: 'codec', mimeType: 'video/H264' },
    { id: 'P1', type: 'candidate-pair', nominated: true, state: 'succeeded', localCandidateId: 'L1', remoteCandidateId: 'R1', currentRoundTripTime: 0.012, ...parts.pair },
    { id: 'L1', type: 'local-candidate', candidateType: parts.local ?? 'host' },
    { id: 'R1', type: 'remote-candidate', candidateType: parts.remote ?? 'host' },
  ];
  if (parts.audio !== undefined) {
    entries.push({ id: 'IT01A1', type: 'inbound-rtp', kind: 'audio', ...parts.audio });
  }
  if (parts.transport !== null) {
    entries.push({ id: 'T01', type: 'transport', bytesReceived: 1_050_000, selectedCandidatePairId: 'P1', ...parts.transport });
  }
  return new Map(entries.map((entry) => [entry.id as string, entry])) as unknown as RTCStatsReport;
}

function sample(parts: ReportParts = {}, at = 0): StatsSample {
  const read = readSample(report(parts), at);
  if (read === null) {
    throw new Error('no sample');
  }
  return read;
}

describe('reading a stats report', () => {
  it('has nothing to read before the video stream exists', () => {
    expect(readSample(new Map() as unknown as RTCStatsReport, 0)).toBeNull();
  });

  it('reads the picture, the decoder, the ping and a LAN route', () => {
    const read = sample();
    expect(read).toMatchObject({ width: 960, height: 540, codec: 'H264', hardware: true, rttMs: 12, route: 'lan', transportBytes: 1_050_000 });
  });

  it('calls a route through a relay a relay, and a public address the internet', () => {
    expect(sample({ local: 'relay', remote: 'srflx' }).route).toBe('relay');
    expect(sample({ remote: 'srflx' }).route).toBe('internet');
  });

  it('leaves out what the browser does not report', () => {
    const read = sample({ inbound: { powerEfficientDecoder: undefined, framesPerSecond: undefined }, transport: null });
    expect(read.hardware).toBeNull();
    expect(read.fps).toBeNull();
    expect(read.transportBytes).toBe(1_000_000);
  });

  it('finds the pair in use without a transport entry', () => {
    expect(sample({ transport: null }).rttMs).toBe(12);
  });
});

describe('figures between two samples', () => {
  it('turns counters into rates per second', () => {
    const before = sample({}, 0);
    const after = sample({ inbound: { bytesReceived: 1_850_000, framesDropped: 5, jitterBufferDelay: 7.8, jitterBufferEmittedCount: 200 } }, 1000);
    const figures = streamFigures(before, after);
    expect(figures.bitrate).toBe(6_800_000);
    expect(figures.dropped).toBe(2);
    expect(figures.droppedTotal).toBe(5);
    expect(figures.bufferMs).toBeCloseTo(40);
    expect(figures.lossPercent).toBeCloseTo(0.1);
  });

  it('works FPS out from the decoded frames when the browser does not give it', () => {
    const before = sample({ inbound: { framesPerSecond: undefined } }, 0);
    const after = sample({ inbound: { framesPerSecond: undefined, framesDecoded: 630 } }, 1000);
    expect(streamFigures(before, after).fps).toBe(30);
  });

  it('starts over on a new connection instead of reading a negative rate', () => {
    const before = sample({ inbound: { bytesReceived: 9_000_000 } }, 0);
    const after = sample({ inbound: { id: 'IT02V1', bytesReceived: 100_000 } }, 1000);
    const figures = streamFigures(before, after);
    expect(figures.bitrate).toBe(0);
    expect(figures.bufferMs).toBeCloseTo(38);
  });

  it('reads 0 on the first sample', () => {
    const figures = streamFigures(null, sample());
    expect(figures.fresh).toBe(true);
    expect(figures.bitrate).toBe(0);
  });
});

describe('the panel text', () => {
  it('has no audio line for a stream without sound', () => {
    const figures = streamFigures(null, sample());
    expect(figures.audio).toBeNull();
    expect(audioLine(figures)).toBe('');
  });

  it('writes the sound bitrate and loss', () => {
    const before = sample({ audio: { bytesReceived: 10_000, packetsLost: 0, packetsReceived: 500 } }, 0);
    const after = sample({ audio: { bytesReceived: 22_000, packetsLost: 1, packetsReceived: 999 } }, 1000);
    const figures = streamFigures(before, after);
    expect(figures.audio).toEqual({ bitrate: 96_000, lossPercent: 0.1 });
    expect(audioLine(figures)).toBe('Audio 96 kbps - Loss 0.1%');
  });

  it('writes megabits with one decimal and data in MB or GB', () => {
    expect(mbps(6_800_000)).toBe('6.8');
    expect(dataSize(412_300_000)).toBe('412 MB');
    expect(dataSize(1_234_000_000)).toBe('1.23 GB');
  });

  it('names the route', () => {
    expect(routeText('lan')).toBe('Direct (LAN)');
    expect(routeText('relay')).toBe('Relay');
    expect(routeText(null)).toBe('');
  });

  it('writes the picture and the link lines, leaving out what is unknown', () => {
    const figures = streamFigures(null, sample());
    expect(pictureLine(figures)).toBe('960x540 - H264 (hardware)');
    expect(linkLine(figures)).toBe('Loss 0.1% - Buffer 38 ms');
    expect(pictureLine({ ...figures, hardware: null, width: 0 })).toBe('H264');
  });
});

describe('graph history', () => {
  it('keeps the last minute', () => {
    let list: number[] = [];
    for (let second = 0; second < HISTORY + 5; second += 1) {
      list = keepLast(list, second);
    }
    expect(list).toHaveLength(HISTORY);
    expect(list[0]).toBe(5);
  });

  it('tops a graph a little over its peak, never under the floor', () => {
    expect(graphMax([1, 2], 5)).toBe(5);
    expect(graphMax([10], 5)).toBe(12);
    expect(graphMax([], 5)).toBe(5);
  });
});
