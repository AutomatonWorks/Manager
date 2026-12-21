/* The manager's video routes (design C2): the browser and the client's agent talk WebRTC to each other, and the
   manager only relays the offer and the answer. Media never goes through it. */

import { request } from '../api';

export interface IceServer {
  urls: string | string[];
  username?: string;
  credential?: string;
}

export interface OfferBody {
  sdp: string;
  type: string;
  automaton: string;
  fps: number;
  maxWidth: number;
  maxBitrate: number;
}

export interface OfferReply {
  streamId: string;
  sdp: string;
  type: RTCSdpType;
  iceServers: IceServer[];
}

/** What the player needs from the server; the session takes it as a parameter so a test can stand in for it. */
export interface VideoApi {
  fetchIceServers: () => Promise<IceServer[]>;
  postOffer: (clientId: string, body: OfferBody) => Promise<OfferReply>;
  /** fire and forget: the stream is over for the player whether or not the manager hears it */
  stopStream: (clientId: string, streamId: string) => void;
}

async function fetchIceServers(): Promise<IceServer[]> {
  const body = await request<{ iceServers: IceServer[] }>('/api/video/ice_servers');
  return body.iceServers;
}

function postOffer(clientId: string, body: OfferBody): Promise<OfferReply> {
  return request<OfferReply>(`/api/clients/${encodeURIComponent(clientId)}/video/offer`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

function stopStream(clientId: string, streamId: string): void {
  void request(`/api/clients/${encodeURIComponent(clientId)}/video/${encodeURIComponent(streamId)}`, { method: 'DELETE' }).catch(() => {
    // the manager also stops a stream when its login session ends or the agent drops
  });
}

export const videoApi: VideoApi = { fetchIceServers, postOffer, stopStream };
