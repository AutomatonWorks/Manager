"""Manager <-> client agent WebSocket protocol: the verbs and the JSON envelope.

Envelope: {"verb": str, "data": any, "id": any}. "data" and "id" are optional; "id" pairs a request with its reply.
Each verb's direction is a convention, not something this module checks.
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple

PROTOCOL_VERSION = 2

# what an agent can do beyond the base protocol, listed in HELLO's "features"
FEATURE_VIDEO = "video"
FEATURE_RUN_REPORT = "runReport"
# the power menu's actions, in the menu's order; HELLO's "power" lists the ones this PC can do
POWER_ACTIONS = ("sleep", "hibernate", "shutdown", "restart")

# client agent -> manager
HELLO = "hello"  # first message: {protocol, clientId, name, version, mac?, ip?, features?: [str], power?: [str]}
# power: the POWER_ACTIONS this PC can do; absent (an old agent) or not a list = none
HEARTBEAT = "heartbeat"
AUTOMATONS = "automatons"  # this PC's automatons, sent after WELCOME and whenever they change: [{id, status, manifest?}]
COMMAND_RESULT = "command_result"  # the reply to a COMMAND, with the same id
# this PC's HoYoLAB accounts (with their tokens) for the manager's notes polling: {"accounts": [{ltoken_v2, ltuid_v2,
# uids: {game: uid}, enabled?, nickname?}]}; each push replaces this PC's set
ACCOUNTS = "accounts"
# the run engine's state, sent on connect and whenever it changes: {state: "running", automaton, step, total} or
# {state: "idle", outcome?: "completed" | "failed" | "halted", reason?}
RUN_EVENT = "run_event"
# the end reports of the current or last run (agent.runs.RunReports), sent on connect once there is one and whenever
# they change, before the RUN_EVENT they belong to: {runId, total, startedAt, endedAt, entries: [...]}
RUN_REPORT = "run_report"
RUN_ARTIFACT = "run_artifact"  # {runId, name, offset in bytes, data in base64, final}
# the reply to a VIDEO_OFFER, with the same id: {sdp, type} or {error}
VIDEO_ANSWER = "video_answer"
# a stream this PC ended on its own (the viewer went away, ICE failed, capture gave up): {streamId, reason}
VIDEO_ENDED = "video_ended"
# this PC's app update, sent on connect and whenever it changes: {available: <version>, state: "idle" | "downloading"
# | "failed", error?} or null when there is none (or the app cannot update itself: not the exe)
UPDATE = "update"
# manager -> client agent
WELCOME = "welcome"  # reply to HELLO: {protocol, serverTime, version}
REJECTED = "rejected"  # the manager refuses the client: {reason}; the socket closes right after
COMMAND = "command"  # an order for this PC (agent.AgentOrders), answered by COMMAND_RESULT with the same id
# a browser's WebRTC offer to watch an automaton's game window, answered by VIDEO_ANSWER with the same id:
# {streamId, sdp, type, automaton, fps, maxWidth, maxBitrate, iceServers: [{urls, username?, credential?}]}
VIDEO_OFFER = "video_offer"
# end one stream: {streamId}. Every stream also ends when the link to the manager drops.
VIDEO_STOP = "video_stop"


class Message(NamedTuple):
    verb: str
    data: Any
    requestId: Any


def Encode(verb: str, data: Any = None, requestId: Any = None) -> str:
    message: dict[str, Any] = {"verb": verb}
    if data is not None:
        message["data"] = data
    if requestId is not None:
        message["id"] = requestId
    return json.dumps(message)


def Decode(raw: str | bytes) -> Message:
    """Malformed input raises ValueError: not JSON, not an object, or without a string verb. One exception type, so
    a caller handles every malformed message with one except, the same one json's errors already hit."""
    message = json.loads(raw)
    if not isinstance(message, dict):
        raise ValueError("message is not a JSON object")  # noqa: TRY004
    verb = message.get("verb")
    if not isinstance(verb, str):
        raise ValueError("message has no verb")  # noqa: TRY004
    return Message(verb, message.get("data"), message.get("id"))
