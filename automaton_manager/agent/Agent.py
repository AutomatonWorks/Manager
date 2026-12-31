"""The client agent: dials the manager, introduces itself and keeps the link alive.

The agent always opens the connection (clients sit behind NAT and are often asleep). A lost link is retried with a
growing wait, reset after every successful session. A rejection (token or protocol) is retried too, slowly: the
user may fix the manager side without restarting this PC's agent.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable
from types import ModuleType
from typing import Any

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from automaton_manager import VERSION
from automaton_manager.agent import AgentOrders
from automaton_manager.agent.accounts.HoyolabAccounts import HoyolabAccounts
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.games import GamePresence
from automaton_manager.agent.machine import LanAddress, PowerControl
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.agent.video import VideoStreams
from automaton_manager.shared import WireProtocol
from automaton_manager.updates.ExeUpdater import ExeUpdater

HEARTBEAT_SECONDS = 15
# the web card's Update order (AgentOrders lists it); answered by the agent itself
SELF_UPDATE = "selfUpdate"
# the power menu order, also answered by the agent itself; the action runs this long after the reply, so it gets out
POWER = "power"
POWER_DELAY_SECONDS = 2
# how often the automatons' state is checked; only a change goes to the manager
STATUS_SECONDS = 3
RUN_STATE_SECONDS = 0.5
FIRST_RETRY_SECONDS = 1
MAX_RETRY_SECONDS = 30
WELCOME_TIMEOUT_SECONDS = 10

log = logging.getLogger("automaton_manager.agent")


class Rejected(Exception):
    pass


class Agent:
    def __init__(self, url: str, token: str, clientId: str, name: str,
                 automatons: LocalAutomatons | None = None, accounts: HoyolabAccounts | None = None,
                 engine: RunEngine | None = None, mac: Callable[[], str] = LanAddress.LanMac,
                 ip: Callable[[], str] = LanAddress.LanIp, updates: ExeUpdater | None = None,
                 power: ModuleType = PowerControl) -> None:
        self.url = url
        self.token = token
        self.clientId = clientId
        self.name = name
        # None: a PC with no automatons configured (and the tests of the link itself)
        self.automatons = automatons
        # None: the tests of the link itself
        self.accounts = accounts
        # runs and queues; its own when the owner keeps none (the tests of the link itself)
        self.engine = engine if (engine is not None) else RunEngine(lambda: self.automatons)
        # the MAC (Wake-on-LAN) and IPv4 (the manager's host probe) sent in the hello; looked up again on every
        # connection, the PC may have moved NIC or network
        self.mac = mac
        self.ip = ip
        # this PC's app update (the desktop exe); None: an agent that cannot update itself
        self.updates = updates
        # Capabilities() and Perform(action) of this PC's power menu; the tests pass a fake
        self.power = power
        self._powerTasks: set[asyncio.Task] = set()
        self.connected = asyncio.Event()
        # the automatons as last sent to the manager (the desktop window shows them too)
        self.snapshot: list[dict] = []

    async def Run(self) -> None:
        """Runs until cancelled."""
        wait = FIRST_RETRY_SECONDS
        while True:
            try:
                await self._Session()
                wait = FIRST_RETRY_SECONDS
            except (OSError, ConnectionClosed, TimeoutError, ValueError) as error:
                log.info("manager link down (%s); retrying in %d s", error, wait)
            except InvalidStatus as error:
                log.warning("manager refused the connection (HTTP %d): check the agent token",
                            error.response.status_code)
                wait = MAX_RETRY_SECONDS
            except Rejected as error:
                log.warning("manager refused this agent: %s", error)
                wait = MAX_RETRY_SECONDS
            except Exception:
                # a session job failing (e.g. an automaton's pipe breaking while it exits) must not end the agent:
                # the desktop backend dies with it and nothing ever reconnects
                log.exception("manager link crashed; retrying in %d s", wait)
            finally:
                self.connected.clear()
            await asyncio.sleep(wait)
            wait = min(wait * 2, MAX_RETRY_SECONDS)

    async def _Session(self) -> None:
        headers = {"Authorization": f"Bearer {self.token}"}
        async with connect(self.url, additional_headers=headers) as socket:
            await self._Introduce(socket)
            self.connected.set()
            log.info("connected to the manager at %s", self.url)
            since = time.monotonic()
            video = VideoStreams.VideoStreams(lambda verb, data, requestId: self._Reply(socket, verb, data, requestId),
                                              self._GameImages)
            jobs = [self._Beat(socket), self._Listen(socket, video)]
            if self.automatons is not None:
                jobs.append(self._Watch(socket))
                jobs.append(self._SendRunState(socket))
            if self.accounts is not None:
                jobs.append(self._SendAccounts(socket))
            if self.updates is not None:
                jobs.append(self._SendUpdate(socket))
            try:
                await _UntilOneEnds(jobs)
            finally:
                log.debug("manager link ending after %d s", time.monotonic() - since)
                # every stream ends with the link, the offers still being answered too
                await video.CloseAll()

    async def _Beat(self, socket: ClientConnection) -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            await socket.send(WireProtocol.Encode(WireProtocol.HEARTBEAT))

    # Sends the automatons at once, then again whenever what the manager would show changes.
    async def _Watch(self, socket: ClientConnection) -> None:
        await asyncio.to_thread(self.automatons.Refresh)
        sent = None
        while True:
            await asyncio.to_thread(self.automatons.RefreshChanged)
            snapshot = await asyncio.to_thread(self.automatons.Snapshot)
            if snapshot != sent:
                _LogSnapshotChange(sent, snapshot)
                await socket.send(WireProtocol.Encode(WireProtocol.AUTOMATONS, snapshot))
                sent = snapshot
                self.snapshot = snapshot
            await asyncio.sleep(STATUS_SECONDS)

    # Sends this PC's HoYoLAB accounts at once (Ultra's _push_accounts), then again whenever the saved file changes:
    # a login or a Delete in the window.
    async def _SendAccounts(self, socket: ClientConnection) -> None:
        stamp: tuple[int, int] | None = None
        sent: dict | None = None
        while True:
            current = self.accounts.Stamp()
            if (sent is None) or (current != stamp):
                stamp = current
                accounts, saved = await asyncio.to_thread(self.accounts.Read)
                payload = {"accounts": accounts, "saved": saved}
                if payload != sent:
                    await socket.send(WireProtocol.Encode(WireProtocol.ACCOUNTS, payload))
                    log.debug("pushed %d account(s)", len(accounts))
                    sent = payload
            await asyncio.sleep(STATUS_SECONDS)

    # Ultra pushed every run change as it happened; here the engine's state is checked twice a second and only a change
    # goes up, starting with the state at connect, so a run that outlived a dropped link still shows.
    # The reports go first: the manager never shows a run as going, or as over, with older reports.
    async def _SendRunState(self, socket: ClientConnection) -> None:
        sent = None
        sentReport = None
        while True:
            state = self.engine.Report()
            for finished in self.engine.runReports.Pending():
                runId = finished["runId"]
                if not sentReport or (sentReport["runId"] != runId):
                    await socket.send(WireProtocol.Encode(WireProtocol.RUN_REPORT, {**finished, "endedAt": None}))
                await self.engine.attachments.Send(socket, runId)
                await socket.send(WireProtocol.Encode(WireProtocol.RUN_REPORT, finished))
                self.engine.runReports.Sent(runId)
                sentReport = finished
            report = self.engine.runReports.Current()
            if report and report["endedAt"] and self.engine.runReports.Pending():
                continue
            if report != sentReport:
                await socket.send(WireProtocol.Encode(WireProtocol.RUN_REPORT, report))
                sentReport = report
            if report:
                await self.engine.attachments.Send(socket, report["runId"])
            if state != sent:
                log.debug("run state: %s", state)
                await socket.send(WireProtocol.Encode(WireProtocol.RUN_EVENT, state))
                sent = state
            await asyncio.sleep(RUN_STATE_SECONDS)

    async def _SendUpdate(self, socket: ClientConnection) -> None:
        sent: object = ()
        while True:
            report = self.updates.Report()
            if report != sent:
                await socket.send(WireProtocol.Encode(WireProtocol.UPDATE, report))
                sent = report
            await asyncio.sleep(STATUS_SECONDS)

    async def _Listen(self, socket: ClientConnection, video: VideoStreams.VideoStreams) -> None:
        async for raw in socket:
            message = WireProtocol.Decode(raw)
            if message.verb == WireProtocol.COMMAND:
                asyncio.create_task(self._Answer(socket, message))
            elif message.verb == WireProtocol.VIDEO_OFFER:
                log.debug("video offer (request %s)", message.requestId)
                video.StartOffer(message.data, message.requestId)
            elif message.verb == WireProtocol.VIDEO_STOP:
                log.debug("video stop: %s", message.data)
                video.StartStop(message.data)
            else:
                log.debug("ignored %s message from the manager", message.verb)

    async def _Reply(self, socket: ClientConnection, verb: str, data: dict, requestId: Any) -> None:
        try:
            await socket.send(WireProtocol.Encode(verb, data, requestId))
        except ConnectionClosed:
            log.info("the manager left before the %s message", verb)

    def _GameImages(self, automatonId: str) -> tuple[str, ...]:
        """The game exe of that automaton, or of every automaton for "" (the stream follows whichever game is in
        front). Empty when this PC has no such automaton: its stream shows the card."""
        if self.automatons is None:
            return ()
        if not automatonId:
            return tuple(image for automaton in self.automatons.automatons if (image := GamePresence.GameImage(automaton)))
        automaton = self.automatons.Lookup(automatonId)
        return () if (automaton is None) else (GamePresence.GameImage(automaton),)

    async def _Answer(self, socket: ClientConnection, message: WireProtocol.Message) -> None:
        order = message.data if isinstance(message.data, dict) else {}
        log.debug("order %s: %s", message.requestId, json.dumps(order, ensure_ascii=False))
        started = time.monotonic()
        if order.get("order") == SELF_UPDATE:
            reply = self._SelfUpdate()
        elif order.get("order") == POWER:
            reply = await self._Power(order)
        elif self.automatons is None:
            reply = {"ok": False, "error": "refused", "detail": "no automatons on this PC"}
        else:
            reply = await asyncio.to_thread(AgentOrders.Handle, self.automatons, self.engine, message.data)
        log.debug("order %s (%s) answered in %.2f s: ok=%s %s", message.requestId, order.get("order"),
                  time.monotonic() - started, reply.get("ok"), reply.get("detail") or reply.get("error") or "")
        try:
            await socket.send(WireProtocol.Encode(WireProtocol.COMMAND_RESULT, reply, message.requestId))
        except ConnectionClosed:
            log.info("the manager left before the reply to order %s", message.requestId)

    def _SelfUpdate(self) -> dict:
        """The web card's Update: needs no automatons, so it is answered here rather than in AgentOrders."""
        if self.updates is None:
            return {"ok": False, "error": "refused", "detail": "This PC's Automaton Manager cannot update itself."}
        return self.updates.StartInstall()

    async def _Power(self, order: dict) -> dict:
        """The power menu: refuses what this PC cannot do, else stops the run and does it after the reply is sent."""
        action = order.get("action")
        supported = await asyncio.to_thread(self.power.Capabilities)
        if (not isinstance(action, str)) or (action not in supported):
            return {"ok": False, "error": "refused", "detail": f"This PC cannot {action}."}
        if self.engine.IsRunning():
            self.engine.Stop()
        task = asyncio.create_task(self._PerformLater(action))
        self._powerTasks.add(task)
        task.add_done_callback(self._powerTasks.discard)
        return {"ok": True, "action": action}

    async def _PerformLater(self, action: str) -> None:
        await asyncio.sleep(POWER_DELAY_SECONDS)
        log.warning("power action: %s", action)
        await asyncio.to_thread(self.power.Perform, action)

    async def _Introduce(self, socket: ClientConnection) -> None:
        hello = {"protocol": WireProtocol.PROTOCOL_VERSION, "clientId": self.clientId, "name": self.name,
                 "version": VERSION, "mac": await asyncio.to_thread(self.mac), "ip": await asyncio.to_thread(self.ip),
                 "features": [*VideoStreams.Features(), WireProtocol.FEATURE_RUN_REPORT],
                 "power": await asyncio.to_thread(self.power.Capabilities)}
        await socket.send(WireProtocol.Encode(WireProtocol.HELLO, hello))
        reply = WireProtocol.Decode(await asyncio.wait_for(socket.recv(), WELCOME_TIMEOUT_SECONDS))
        if reply.verb == WireProtocol.REJECTED:
            raise Rejected((reply.data or {}).get("reason", "no reason given"))
        if reply.verb != WireProtocol.WELCOME:
            raise Rejected(f"expected welcome, got {reply.verb}")


def _SnapshotSummary(snapshot: list[dict] | None) -> dict[str, str]:
    """Per automaton, what the window and the dashboard show of it, without the manifest."""
    summary = {}
    for entry in snapshot or []:
        status = entry.get("status") or {}
        game = entry.get("game") or {}
        parts = [f"app={status.get('state')}", f"game={game.get('state')}"]
        for key in ("macro", "step", "busy"):
            if status.get(key):
                parts.append(f"{key}={status.get(key)}")
        if entry.get("missing"):
            parts.append("missing")
        summary[str(entry.get("id"))] = " ".join(parts)
    return summary


def _LogSnapshotChange(before: list[dict] | None, after: list[dict]) -> None:
    """Only the automatons whose state changed; a change only in a manifest (an update) is named as such."""
    old, new = _SnapshotSummary(before), _SnapshotSummary(after)
    changed = [f"{name}: {state}" for name, state in new.items() if old.get(name) != state]
    gone = [f"{name}: removed" for name in old if name not in new]
    if changed or gone:
        log.debug("automatons: %s", "; ".join(changed + gone))
    elif before is not None:
        log.debug("automatons: manifest changed")


async def _UntilOneEnds(jobs: list) -> None:
    """Runs the jobs together until one ends (the link closed); the rest are cancelled and its error is raised."""
    tasks = [asyncio.ensure_future(job) for job in jobs]
    try:
        done, _pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            if task.exception() is not None:
                raise task.exception()
    finally:
        for task in tasks:
            task.cancel()
