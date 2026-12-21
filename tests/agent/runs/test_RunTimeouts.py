"""The run timeouts of Settings > General: the route's checks and what it stores in server.json, the backup's prefs
section (round trip, warnings, Clear), the agent refusing a run with bad ones, and an agent.json from before the
timeouts moved to the manager still loading."""

from __future__ import annotations

import json

import pytest
from FakeAutomatons import FakePlatform, InstallFake

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.AgentConfig import AgentConfig
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.shared.JsonConfig import ConfigUnreadable

DEFAULTS = {"launchTimeout": 1800, "stallTimeout": 600}


@pytest.fixture(name="api")
def ApiFixture(client):
    return client


def test_TheTimeoutsStartAtTheirDefaultsAndAreSavedInServerJson(api, dataDir):
    assert api.get("/api/run_timeouts").json() == DEFAULTS
    assert api.put("/api/run_timeouts", json={"stallTimeout": 0}).json() == {"launchTimeout": 1800, "stallTimeout": 0}
    assert api.put("/api/run_timeouts", json={"launchTimeout": 86400}).json()["launchTimeout"] == 86400
    saved = ServerConfig.Load(dataDir)
    assert (saved.launchTimeout, saved.stallTimeout) == (86400, 0)


@pytest.mark.parametrize(("body", "reason"), [
    ({"launchTimeout": -1}, "launchTimeout must be a whole number of seconds from 0 to 86400"),
    ({"stallTimeout": 86401}, "stallTimeout must be a whole number of seconds from 0 to 86400"),
    ({"launchTimeout": 1.5}, "launchTimeout must be a whole number"),
    ({"launchTimeout": "60"}, "launchTimeout must be a whole number"),
    ({"stallTimeout": None}, "stallTimeout must be a whole number"),
    ({"stallTimeout": True}, "stallTimeout must be a whole number"),
    ({"timeout": 5}, "unknown timeout field(s): timeout"),
    ([], "timeouts must be an object"),
])
def test_ABadValueIsA422WithItsReasonAndNothingChanges(api, body, reason):
    response = api.put("/api/run_timeouts", json=body)
    assert response.status_code == 422
    assert reason in response.json()["detail"]
    assert api.get("/api/run_timeouts").json() == DEFAULTS


def _Restore(api, prefs):
    bundle = {"kind": "automaton-manager-backup", "version": 2, "sections": {"prefs": prefs}}
    return api.post("/api/backups/restore", json={"bundle": bundle, "sections": ["prefs"]}).json()


def test_TheBackupKeepsThemAndClearPutsTheDefaultsBack(api):
    api.put("/api/run_timeouts", json={"launchTimeout": 900, "stallTimeout": 120})
    bundle = api.get(f"/api/backups/{api.post('/api/backups').json()['name']}").json()
    prefs = bundle["sections"]["prefs"]
    assert (prefs["launchTimeout"], prefs["stallTimeout"]) == (900, 120)
    api.post("/api/backups/clear", json={"sections": ["prefs"]})
    assert api.get("/api/run_timeouts").json() == DEFAULTS
    assert _Restore(api, prefs)["warnings"] == []
    assert api.get("/api/run_timeouts").json() == {"launchTimeout": 900, "stallTimeout": 120}


def test_ARestoreSkipsBadTimeoutsWithAWarning(api):
    result = _Restore(api, {"launchTimeout": 100000, "stallTimeout": 30})
    assert result["warnings"] == ["pref 'launchTimeout' skipped: 100000 is not a valid value"]
    assert api.get("/api/run_timeouts").json() == {"launchTimeout": 1800, "stallTimeout": 30}


def test_AServerJsonWithABadTimeoutIsNotOverwritten(tmp_path):
    (tmp_path / "server.json").write_text(json.dumps({"stallTimeout": -5}), encoding="utf-8")
    with pytest.raises(ConfigUnreadable, match="stallTimeout"):
        ServerConfig.Load(tmp_path)


def test_TheAgentRefusesARunWithBadTimeouts(tmp_path):
    automatons = LocalAutomatons([{"exe": str(InstallFake(tmp_path / "fake"))}], FakePlatform())
    order = {"order": "run", "runId": "abc",
             "steps": [{"automaton": "Fake-Automaton", "kind": "launch", "target": "dailies"}],
             "timeouts": {"launchTimeout": "soon"}}
    reply = AgentOrders.Handle(automatons, RunEngine(lambda: automatons), order)
    assert reply == {"ok": False, "error": "refused",
                     "detail": "launchTimeout must be a whole number of seconds from 0 to 86400"}


def test_AnOldAgentJsonWithTheWindowsRunOptionsStillLoads(tmp_path):
    old = {"mode": "standalone", "clientId": "abc", "launchTimeout": 900, "stallTimeout": 0, "whenDone": "shutdown",
           "automatons": [{"exe": "C:/Games/ZZZ-Automaton.exe", "dataDir": "", "enabled": False,
                           "launchMode": "dailies", "onFinish": "close", "timeout": 300}]}
    (tmp_path / "agent.json").write_text(json.dumps(old), encoding="utf-8")
    config = AgentConfig.Load(tmp_path)
    assert (config.clientId, config.automatons[0]["exe"]) == ("abc", "C:/Games/ZZZ-Automaton.exe")
    assert not hasattr(config, "whenDone")
