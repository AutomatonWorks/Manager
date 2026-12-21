import asyncio
import time

from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME, FAKE_TOKEN

from automaton_manager.agent.Agent import Agent


def _WaitFor(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            raise TimeoutError("condition never became true")
        time.sleep(0.05)


def test_AgentConnectsAndShowsUpOnTheManager(liveServer):
    agent = Agent(liveServer.agentUrl, FAKE_TOKEN, FAKE_CLIENT_ID, FAKE_CLIENT_NAME)

    async def Scenario():
        task = asyncio.create_task(agent.Run())
        await asyncio.wait_for(agent.connected.wait(), 5)
        names = await asyncio.to_thread(lambda: [entry["name"] for entry in liveServer.Clients()])
        task.cancel()
        return names

    assert asyncio.run(Scenario()) == [FAKE_CLIENT_NAME]
    _WaitFor(lambda: [entry["online"] for entry in liveServer.Clients()] == [False])


def test_AgentWithAWrongTokenNeverConnects(liveServer):
    agent = Agent(liveServer.agentUrl, "wrong-token", FAKE_CLIENT_ID, FAKE_CLIENT_NAME)

    async def Scenario():
        task = asyncio.create_task(agent.Run())
        await asyncio.sleep(1)
        task.cancel()
        return agent.connected.is_set()

    assert asyncio.run(Scenario()) is False
    assert liveServer.Clients() == []
