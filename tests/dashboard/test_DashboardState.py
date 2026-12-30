"""What the dashboard remembers per client (routes.Clients, server.DashboardState): the dropdowns and the staged queue,
merged slice by slice, cleaned of what the agent does not read, and dropped with the client."""

from __future__ import annotations

from conftest import FAKE_CLIENT_ID, FAKE_CLIENT_NAME


def _Put(client, body: dict) -> dict:
    response = client.put(f"/api/dashboard_state/{FAKE_CLIENT_ID}", json=body)
    response.raise_for_status()
    return response.json()


def test_TheStateStartsEmpty(client):
    assert client.get("/api/dashboard_state").json() == {"clients": {}}


def test_ASelectionAndAQueueAreKeptAndMergedApart(client):
    _Put(client, {"selection": {"automaton": "Fake-Automaton", "mode": "mode:dailies", "onFinish": "minimize"}})
    step = {"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "close", "label": "Alpha",
            "preset": {"account": "0", "values": {"PresetStage": {"type": 2, "stage": 1}}}}
    _Put(client, {"queue": [step]})
    entry = client.get("/api/dashboard_state").json()["clients"][FAKE_CLIENT_ID]
    assert entry["selection"] == {"automaton": "Fake-Automaton", "mode": "mode:dailies", "onFinish": "minimize"}
    assert entry["queue"] == [step]


def test_SeparateSlotsSurviveSavingAndReloadingOneGame(client):
    steps = [{"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "none",
              "account": slot, "accountName": name} for slot, name in (("4", "Alt"), ("0", "Main"))]
    selection = dict(steps[0])
    steps[0]["waitForUser"] = True
    _Put(client, {"selection": selection, "queue": steps})
    saved = client.get("/api/dashboard_state").json()["clients"][FAKE_CLIENT_ID]
    assert saved["queue"] == steps
    assert saved["selection"] == selection


def test_AStepKeepsOnlyWhatTheAgentReads(client):
    raw = [{"automaton": "Fake-Automaton", "mode": "dailies", "script": "format c:", "preset": {"values": {}}},
           {"mode": "dailies"}, "nonsense"]
    [step] = _Put(client, {"queue": raw})["queue"]
    assert step == {"automaton": "Fake-Automaton", "onFinish": "none", "mode": "dailies"}


def test_ADisabledStepStaysDisabled(client):
    step = {"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "none"}
    queue = [{**step, "disabled": True}, {**step, "disabled": False}, {**step, "disabled": "yes"}]
    assert _Put(client, {"queue": queue})["queue"] == [{**step, "disabled": True}, step, step]


def test_AnOversizedQueueIsCut(client):
    queue = [{"automaton": "Fake-Automaton", "mode": "dailies"}] * 60
    assert len(_Put(client, {"queue": queue})["queue"]) == 50


def test_DismissedUpdatesAreKeptPerAutomatonAndLeaveTheQueueAlone(client):
    step = {"automaton": "Fake-Automaton", "mode": "dailies", "onFinish": "none"}
    _Put(client, {"queue": [step]})
    _Put(client, {"dismissedUpdates": {"Fake-Automaton": "1.3.0"}})
    _Put(client, {"dismissedUpdates": {"Other-Automaton": "2.0.0", "Broken-Automaton": 3}})
    _Put(client, {"dismissedUpdates": {"Fake-Automaton": "1.4.0"}})
    entry = client.get("/api/dashboard_state").json()["clients"][FAKE_CLIENT_ID]
    assert entry["dismissedUpdates"] == {"Fake-Automaton": "1.4.0", "Other-Automaton": "2.0.0"}
    assert entry["queue"] == [step]


def test_DismissVersionsTogetherAndKeepOlderAutomatonDismissalsAndPicks(client):
    _Put(client, {"selection": {"mode": "dailies"}, "dismissedUpdates": {"Other": "1.0"}})
    body = {"manager": "2.0", "clients": {FAKE_CLIENT_ID: "2.1"}, "automatons": {FAKE_CLIENT_ID: {"Game": "3.0"}}}
    client.put("/api/dashboard_state/updates/dismiss", json=body).raise_for_status()
    data = client.get("/api/dashboard_state").json()
    assert data["dismissedManagerVersion"] == "2.0"
    entry = data["clients"][FAKE_CLIENT_ID]
    assert entry["dismissedClientVersion"] == "2.1"
    assert entry["dismissedUpdates"] == {"Other": "1.0", "Game": "3.0"}
    assert entry["selection"] == {"mode": "dailies"}


def test_ForgettingAClientDropsItsState(client):
    registry = client.app.state.context.registry
    registry.Disconnect(registry.Connect(FAKE_CLIENT_ID, FAKE_CLIENT_NAME, "1.0.0"))
    _Put(client, {"queue": [{"automaton": "Fake-Automaton", "mode": "dailies"}]})
    client.delete(f"/api/clients/{FAKE_CLIENT_ID}").raise_for_status()
    assert client.get("/api/dashboard_state").json() == {"clients": {}}
