import asyncio
import time

from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN

from automaton_manager.agent.Agent import Agent
from automaton_manager.server.clients.ClientRegistry import ClientRegistry
from automaton_manager.shared import WireProtocol


def _WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.05)


class FakePower:
    """Stands in for agent.PowerControl: nothing here ever reaches the real PC."""

    def __init__(self, supported):
        self.supported = supported
        self.performed = []

    def Capabilities(self):
        return list(self.supported)

    def Perform(self, action):
        self.performed.append(action)


def _Command(server, action):
    return server.http.post(f"/api/clients/{FAKE_CLIENT_ID}/command", json={"action": "power", "data": {"action": action}},
                            timeout=10)


def _WithAgent(liveServer, power, scenario):
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, power=power)

    async def Run():
        task = asyncio.create_task(agent.Run())
        try:
            return await asyncio.to_thread(scenario)
        finally:
            task.cancel()

    return asyncio.run(Run())


def test_PowerActionsAreInTheMenusOrder():
    assert WireProtocol.POWER_ACTIONS == ("sleep", "hibernate", "shutdown", "restart")


def test_TheRegistryKeepsTheKnownActionsInOrderAndNoneOffline():
    registry = ClientRegistry()
    record = registry.Connect("c1", "PC", "1", power=["restart", "bogus", "sleep"])
    assert registry.List()[0]["power"] == ["sleep", "restart"]
    registry.Disconnect(record)
    assert registry.List() == [] or registry.List()[0]["power"] == []


def test_AnOfflineKnownClientHasNoPower(tmp_path):
    registry = ClientRegistry(tmp_path)
    record = registry.Connect("c1", "PC", "1", power=["sleep"])
    registry.Disconnect(record)
    entry = registry.List()[0]
    assert (entry["online"], entry["power"]) == (False, [])


def test_AnAgentWithoutAPowerListOrANonListMeansNone():
    registry = ClientRegistry()
    registry.Connect("c1", "PC", "1")
    registry.Connect("c2", "PC2", "1", power="sleep")
    assert [entry["power"] for entry in registry.List()] == [[], []]


def test_TheHelloCarriesThePowerList(liveServer):
    power = FakePower(["sleep", "shutdown", "restart"])

    def Scenario():
        _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["online"])
        return liveServer.Clients()[0]["power"]

    assert _WithAgent(liveServer, power, Scenario) == ["sleep", "shutdown", "restart"]


def test_TheCommandRouteRejectsAnUnknownAction(liveServer):
    power = FakePower(["sleep"])

    def Scenario():
        _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["online"])
        return [_Command(liveServer, "hack").status_code, _Command(liveServer, "").status_code]

    assert _WithAgent(liveServer, power, Scenario) == [422, 422]
    assert power.performed == []


def test_TheAgentRefusesWhatThePcCannotDo(liveServer):
    power = FakePower(["sleep", "shutdown", "restart"])

    def Scenario():
        _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["online"])
        return _Command(liveServer, "hibernate").json()["result"]

    result = _WithAgent(liveServer, power, Scenario)
    assert (result["ok"], result["error"]) == (False, "refused")
    assert power.performed == []


def test_TheAgentAcceptsASupportedActionAndDoesItAfterTheReply(liveServer, monkeypatch):
    monkeypatch.setattr("automaton_manager.agent.Agent.POWER_DELAY_SECONDS", 0.2)
    power = FakePower(["sleep", "hibernate", "shutdown", "restart"])

    def Scenario():
        _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["online"])
        result = _Command(liveServer, "hibernate").json()["result"]
        performedWithTheReply = list(power.performed)
        _WaitFor(lambda: power.performed)
        return result, performedWithTheReply

    result, early = _WithAgent(liveServer, power, Scenario)
    assert result == {"ok": True, "action": "hibernate"}
    assert early == []
    assert power.performed == ["hibernate"]


def test_ARunningEngineIsStoppedBeforeThePowerAction(liveServer, monkeypatch):
    monkeypatch.setattr("automaton_manager.agent.Agent.POWER_DELAY_SECONDS", 0.05)
    power = FakePower(["shutdown"])
    stops = []
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME, power=power)
    monkeypatch.setattr(agent.engine, "IsRunning", lambda: True)
    monkeypatch.setattr(agent.engine, "Stop", lambda: stops.append(1))

    async def Run():
        task = asyncio.create_task(agent.Run())
        try:
            await asyncio.to_thread(lambda: _WaitFor(lambda: liveServer.Clients() and liveServer.Clients()[0]["online"]))
            result = await asyncio.to_thread(lambda: _Command(liveServer, "shutdown").json()["result"])
            await asyncio.to_thread(lambda: _WaitFor(lambda: power.performed))
            return result
        finally:
            task.cancel()

    assert asyncio.run(Run()) == {"ok": True, "action": "shutdown"}
    assert stops == [1]
