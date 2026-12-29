import json
import os

import pytest
from FakeAutomatons import PIPE, FakePlatform, InstallFake, ManifestJson

from automaton_manager.agent import AgentOrders
from automaton_manager.agent.automatons import AutomatonManifest
from automaton_manager.agent.automatons.AutomatonManifest import ManifestError
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons, OrderRefused
from automaton_manager.agent.runs.RunEngine import RunEngine


def _Automatons(tmp_path, running=False, manifest=None):
    exe = InstallFake(tmp_path / "fake", manifest)
    platform = FakePlatform(running)
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    automatons.Refresh()
    return automatons, platform, exe


def test_TheManifestIsReadByKey():
    manifest = AutomatonManifest.Parse(ManifestJson())
    assert [mode.key for mode in manifest.launchModes] == ["open_game", "dailies"]
    assert manifest.remoteApi.pipe == PIPE
    assert manifest.ToJson()["macros"][1] == {"id": "fishing", "label": "Fishing", "section": "Fun",
                                             "needsGui": True, "stagePicker": None}


def test_TheLockCatalogReachesTheDashboardWithEachResetKind():
    raw = ManifestJson()
    raw["locks"] = [{"id": "HollowZero", "reset": "weekly", "cooldown_hours": 0, "quota": None},
                    {"id": "Dailies", "reset": "daily"}]
    assert AutomatonManifest.Parse(raw).ToJson()["locks"] == [{"id": "HollowZero", "reset": "weekly"},
                                                              {"id": "Dailies", "reset": "daily"}]


@pytest.mark.parametrize(("version", "message"), [
    (4, "Fake-Automaton is outdated. Update it to the latest version."),
    (None, "Fake-Automaton is outdated. Update it to the latest version."),
    (6, "Fake-Automaton is newer than this Automaton Manager. Update Automaton Manager."),
])
def test_AnUnknownManifestVersionSaysWhatToUpdate(version, message):
    with pytest.raises(ManifestError) as refused:
        AutomatonManifest.Parse(ManifestJson(version))
    assert str(refused.value) == message


def test_ABrokenManifestSaysToUpdateTheAutomaton():
    raw = ManifestJson()
    del raw["remote_api"]
    with pytest.raises(ManifestError) as refused:
        AutomatonManifest.Parse(raw)
    assert str(refused.value) == "Fake-Automaton could not be read. Update it to the latest version."


def test_TheNewestOfSeveralManifestsIsRead(tmp_path):
    old = tmp_path / "Old-Automaton.manifest.json"
    new = tmp_path / "Fake-Automaton.manifest.json"
    old.write_text("{}", encoding="utf-8")
    new.write_text("{}", encoding="utf-8")
    os.utime(old, (1_000_000, 1_000_000))
    assert AutomatonManifest.FindIn(tmp_path) == new


def test_AClosedAutomatonShowsClosedWithItsManifest(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path)
    [entry] = automatons.Snapshot()
    assert entry["id"] == "Fake-Automaton"
    assert entry["status"] == {"state": "closed"}
    assert entry["manifest"]["appVersion"] == "1.2.3"
    assert ("export", str(tmp_path / "fake" / "Fake-Automaton.exe")) not in platform.calls


def test_AnExeNewerThanItsManifestRewritesIt(tmp_path):
    exe = InstallFake(tmp_path / "fake")
    manifestTime = os.path.getmtime(tmp_path / "fake" / "Fake-Automaton.manifest.json")
    os.utime(exe, (manifestTime + 10, manifestTime + 10))
    platform = FakePlatform()
    LocalAutomatons([{"exe": str(exe)}], platform).Refresh()
    assert platform.calls == [("export", str(exe))]


def test_AManifestRewrittenByAnUpdateIsReadAgain(tmp_path):
    automatons, _platform, exe = _Automatons(tmp_path)
    manifestPath = exe.with_name("Fake-Automaton.manifest.json")
    writtenAt = os.path.getmtime(manifestPath)
    manifestPath.write_text(json.dumps({**ManifestJson(), "app_version": "1.3.0"}), encoding="utf-8")
    os.utime(manifestPath, (writtenAt + 10, writtenAt + 10))
    automatons.RefreshChanged()
    [entry] = automatons.Snapshot()
    assert entry["manifest"]["appVersion"] == "1.3.0"


def test_ABrokenManifestIsReportedNotHidden(tmp_path):
    automatons, _platform, _exe = _Automatons(tmp_path, manifest=ManifestJson(4))
    [entry] = automatons.Snapshot()
    assert entry["status"]["state"] == "broken"
    assert entry["status"]["problem"] == "Fake-Automaton is outdated. Update it to the latest version."


def test_ARunGoesThroughThePipeWhenTheAppIsOpen(tmp_path):
    automatons, platform, _exe = _Automatons(tmp_path, running=True)
    platform.pipeReplies["launch"] = {"ok": True, "runId": "r1"}
    assert automatons.Run("Fake-Automaton", "launch", "dailies", "r1") == {"ok": True, "runId": "r1"}
    assert platform.calls[-1] == ("pipe", PIPE, {"v": 1, "op": "launch", "mode": "dailies", "runId": "r1"})


def test_AClosedAppIsStartedWithTheRunOnItsCommandLine(tmp_path):
    automatons, platform, exe = _Automatons(tmp_path)
    assert automatons.Run("Fake-Automaton", "macro", "claim", "r2")["started"] is True
    assert platform.calls[-1] == ("start", str(exe), "macro", "claim", "r2", None)


@pytest.mark.parametrize(("kind", "target", "reason"), [
    ("launch", "format_disk", "Fake-Automaton is outdated"),
    ("macro", "fishing", "can't be started remotely"),
    ("macro", "nope", "Fake-Automaton is outdated"),
    ("shell", "dir", "unknown run kind"),
])
def test_AClosedAppIsNeverStartedForSomethingItDoesNotOffer(tmp_path, kind, target, reason):
    automatons, platform, _exe = _Automatons(tmp_path)
    with pytest.raises(OrderRefused, match=reason):
        automatons.Run("Fake-Automaton", kind, target, "r3")
    assert not [call for call in platform.calls if call[0] == "start"]


def test_SettingsUseTheCliWhenTheAppIsClosed(tmp_path):
    automatons, platform, exe = _Automatons(tmp_path)
    reply = AgentOrders.Handle(automatons, RunEngine(lambda: automatons), {"order": "settings", "automaton": "Fake-Automaton",
                                            "request": {"op": "read", "account": "0"}})
    assert reply == {"ok": True, "applied": "now"}
    assert platform.calls[-1] == ("cli", str(exe), {"v": 1, "op": "read", "account": "0"})


@pytest.mark.parametrize("op", ["launch", "macro", "status", "delete"])
def test_TheSettingsOrderCannotCarryOtherOps(tmp_path, op):
    automatons, platform, _exe = _Automatons(tmp_path)
    reply = AgentOrders.Handle(automatons, RunEngine(lambda: automatons), {"order": "settings", "automaton": "Fake-Automaton",
                                            "request": {"op": op}})
    assert reply["error"] == "refused"
    assert not [call for call in platform.calls if call[0] == "cli"]


def test_AnUnknownAutomatonIsRefused(tmp_path):
    automatons, _platform, _exe = _Automatons(tmp_path)
    with pytest.raises(OrderRefused, match="no automaton Other"):
        automatons.Run("Other", "launch", "dailies", "r4")
