import type { ClientInfo } from '../api';

export function testClient(overrides: Partial<ClientInfo> = {}): ClientInfo {
  return {
    clientId: 'c1',
    name: 'Desk',
    version: '0.66.3',
    online: true,
    connectedAt: 100,
    lastSeen: 100,
    automatons: [],
    mac: '',
    ip: '',
    hostReachable: null,
    run: null,
    runAge: null,
    ...overrides,
  };
}
