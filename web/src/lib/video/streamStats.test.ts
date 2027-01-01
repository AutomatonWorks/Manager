import { describe, expect, it } from 'vitest';
import { graphSegments } from './graphSegments';
import { graphMax, HISTORY, keepLast, type Point } from './statsHistory';
import { dataSize, footRows, mbps, routeText } from './statsText';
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

  it('tells a ping of 0 from a missing one', () => {
    expect(sample({ pair: { currentRoundTripTime: 0 } }).rttMs).toBe(0);
    expect(sample({ pair: { currentRoundTripTime: undefined } }).rttMs).toBeNull();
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
  it('pairs the picture with its codec and the video loss with the buffer, and has no audio row without sound', () => {
    const figures = streamFigures(null, sample());
    expect(figures.audio).toBeNull();
    expect(footRows(figures)).toEqual([
      { left: '960x540', right: 'H264 (hardware)' },
      { left: 'Video loss 0.1%', right: 'Buffer 38 ms' },
    ]);
  });

  it('writes the sound bitrate and loss', () => {
    const before = sample({ audio: { bytesReceived: 10_000, packetsLost: 0, packetsReceived: 500 } }, 0);
    const after = sample({ audio: { bytesReceived: 22_000, packetsLost: 1, packetsReceived: 999 } }, 1000);
    const figures = streamFigures(before, after);
    expect(figures.audio).toEqual({ bitrate: 96_000, lossPercent: 0.1 });
    expect(footRows(figures)[2]).toEqual({ left: 'Audio loss 0.1%', right: '96 kbps' });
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

  it('leaves out of the rows what the browser does not report', () => {
    const figures = streamFigures(null, sample());
    expect(footRows({ ...figures, hardware: false })[0].right).toBe('H264 (software)');
    expect(footRows({ ...figures, hardware: null, width: 0 })[0]).toEqual({ left: '', right: 'H264' });
    expect(footRows({ ...figures, codec: '', width: 0, bufferMs: null })).toEqual([{ left: 'Video loss 0.1%', right: '' }]);
  });
});

describe('graph history', () => {
  it('keeps the last minute', () => {
    let list: Point[] = [];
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
    expect(graphMax([null, 10, null], 5)).toBe(12);
  });

  it('keeps a second without a reading in its place', () => {
    let list: Point[] = [];
    for (const value of [12, null, 0]) {
      list = keepLast(list, value);
    }
    expect(list).toEqual([12, null, 0]);
  });
});

describe('the line of a graph', () => {
  // one unit per second across, one per unit of value down
  const box = { width: HISTORY - 1, height: 12 };

  it('ends at the right edge and is one piece without gaps', () => {
    expect(graphSegments([0, 5, 10], 10, box)).toEqual([[{ x: 57, y: 11 }, { x: 58, y: 6 }, { x: 59, y: 1 }]]);
  });

  it('breaks at missing readings without moving the rest, and draws a real 0', () => {
    expect(graphSegments([10, 10, null, null, 0, 0], 10, box)).toEqual([
      [{ x: 54, y: 1 }, { x: 55, y: 1 }],
      [{ x: 58, y: 11 }, { x: 59, y: 11 }],
    ]);
  });

  it('draws a lone reading as a short dash inside the box', () => {
    expect(graphSegments([10, null, 0], 10, box)).toEqual([
      [{ x: 56.5, y: 1 }, { x: 57.5, y: 1 }],
      [{ x: 58.5, y: 11 }, { x: 59, y: 11 }],
    ]);
  });

  it('has nothing to draw without readings', () => {
    expect(graphSegments([], 10, box)).toEqual([]);
    expect(graphSegments([null, null], 10, box)).toEqual([]);
  });
});
