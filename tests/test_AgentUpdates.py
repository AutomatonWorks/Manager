import asyncio
import time

from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN

from automaton_manager.agent.Agent import Agent
from automaton_manager.updates.ExeUpdater import ExeUpdater
from automaton_manager.updates.Published import Release

NEWER = "99.0.0"
# the agent's change check, every 3 s for real
FAST_POLL_SECONDS = 0.05


def _WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.05)


def test_TheWebCardsUpdateReachesThePc(liveServer, tmp_path, monkeypatch):
    monkeypatch.setattr("automaton_manager.agent.Agent.STATUS_SECONDS", FAST_POLL_SECONDS)
    started = []

    def Download(release, target):
        started.append(release.version)
        raise OSError("offline")

    updater = ExeUpdater(tmp_path / "AutomatonManager.exe",
                         latestRelease=lambda: Release(NEWER, "page", "exe", 1, ""), download=Download)
    updater.Check()
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, updates=updater)

    def Scenario():
        _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["update"])
        assert liveServer.Clients()[0]["update"] == {"available": NEWER, "state": "idle"}
        reply = liveServer.http.post(f"/api/clients/{FAKE_CLIENT_ID}/command", json={"action": "self_update"},
                                     timeout=10).json()
        assert reply["result"] == {"ok": True}
        _WaitFor(lambda: (liveServer.Clients()[0]["update"] or {}).get("state") == "failed")

    async def Run():
        task = asyncio.create_task(agent.Run())
        try:
            await asyncio.to_thread(Scenario)
        finally:
            task.cancel()

    asyncio.run(Run())
    assert started == [NEWER]


def test_AnAgentThatCannotUpdateRefuses(liveServer):
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME)

    def Scenario():
        _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["online"])
        assert liveServer.Clients()[0]["update"] is None
        return liveServer.http.post(f"/api/clients/{FAKE_CLIENT_ID}/command", json={"action": "self_update"},
                                    timeout=10).json()

    async def Run():
        task = asyncio.create_task(agent.Run())
        try:
            return await asyncio.to_thread(Scenario)
        finally:
            task.cancel()

    assert asyncio.run(Run())["result"]["error"] == "refused"
