import { describe, expect, it } from 'vitest';
import { stateLabel } from './stateLabel';

describe('stateLabel', () => {
  it('calls a connected stream Live', () => {
    expect(stateLabel('connected')).toEqual({ text: 'Live', tone: 'live' });
  });

  it('marks a lost stream', () => {
    expect(stateLabel('disconnected')).toEqual({ text: 'Disconnected', tone: 'lost' });
    expect(stateLabel('failed')).toEqual({ text: 'Failed', tone: 'lost' });
    expect(stateLabel('client went offline')).toEqual({ text: 'Client went offline', tone: 'lost' });
  });

  it('words both connecting states the same, without a colour', () => {
    expect(stateLabel('connecting...')).toEqual({ text: 'Connecting...', tone: '' });
    expect(stateLabel('connecting')).toEqual({ text: 'Connecting...', tone: '' });
  });

  it('starts any other state with a capital, and leaves no state empty', () => {
    expect(stateLabel('closed')).toEqual({ text: 'Closed', tone: '' });
    expect(stateLabel('')).toEqual({ text: '', tone: '' });
  });
});
