/* How the player words and colours the session's state next to the title. */

export interface StateLabel {
  text: string;
  tone: 'live' | 'lost' | '';
}

const LABELS: Record<string, StateLabel> = {
  connecting: { text: 'Connecting...', tone: '' },
  connected: { text: 'Live', tone: 'live' },
  disconnected: { text: 'Disconnected', tone: 'lost' },
  failed: { text: 'Failed', tone: 'lost' },
  'client went offline': { text: 'Client went offline', tone: 'lost' },
};

export function stateLabel(state: string): StateLabel {
  return LABELS[state] ?? { text: state.charAt(0).toUpperCase() + state.slice(1), tone: '' };
}
