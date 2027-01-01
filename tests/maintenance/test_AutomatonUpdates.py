from conftest import OFFLINE_SOURCES, LogIn, NoPing, OfflineIcons, OfflinePages, OfflinePush
from FakeAutomatons import ManifestJson
from fastapi.testclient import TestClient

from automaton_manager.agent.automatons import AutomatonManifest
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.updates.AutomatonUpdates import AutomatonUpdates
from automaton_manager.updates.Published import Release

REPO = "AutomatonWorks/Fake-Automaton"


def _Manifest(version: str, repo: str = REPO) -> dict:
    return AutomatonManifest.Parse({**ManifestJson(), "app_version": version, "release_repo": repo}).ToJson()


def _Client(name: str, *manifests: dict) -> dict:
    return {"name": name, "automatons": [{"id": manifest["app"], "manifest": manifest} for manifest in manifests]}


def _Release(version: str) -> Release:
    return Release(version, f"https://example.invalid/{version}", "https://example.invalid/exe", 1, "")


def _NoClose(tags: list[str]) -> None:
    raise AssertionError(f"closed {tags}")


def test_ManifestCarriesItsReleaseRepo():
    assert AutomatonManifest.Parse({**ManifestJson(), "release_repo": REPO}).releaseRepo == REPO
    # an automaton older than the field still loads, it just is never checked
    assert AutomatonManifest.Parse(ManifestJson()).releaseRepo == ""


def test_ANewerReleaseIsAnnouncedOncePerVersion(tmp_path):
    clients = [_Client("Desk PC", _Manifest("1.2.3")), _Client("Laptop", _Manifest("1.3.0"))]
    asked, pushes = [], []

    def Latest(repo, asset):
        asked.append((repo, asset))
        return _Release("1.3.0")

    def Notify(title, body, tag):
        pushes.append((title, body, tag))
        return 1

    updates = AutomatonUpdates(tmp_path, lambda: clients, Latest, Notify, _NoClose)
    updates.CheckOnce()
    updates.CheckOnce()
    # a restart reads what was announced
    AutomatonUpdates(tmp_path, lambda: clients, Latest, Notify, _NoClose).CheckOnce()

    assert asked[0] == (REPO, "Fake-Automaton.exe")
    assert pushes == [("Fake-Automaton 1.3.0 is available", "", f"update:{REPO}")]
    assert updates.Releases() == {REPO: {"version": "1.3.0", "url": "https://example.invalid/1.3.0"}}


def test_TheAnnouncementIsClosedOnceEveryPcHasTheVersion(tmp_path):
    clients = [_Client("Desk PC", _Manifest("1.2.3")), _Client("Laptop", _Manifest("1.2.3"))]
    closed = []
    updates = AutomatonUpdates(tmp_path, lambda: clients, lambda repo, asset: _Release("1.3.0"),
                               lambda title, body, tag: 1, closed.extend)
    updates.CheckOnce()
    clients[0] = _Client("Desk PC", _Manifest("1.3.0"))
    updates.CloseInstalled()
    assert closed == []
    saved, clients[:] = list(clients), [_Client("Desk PC"), _Client("Laptop")]
    updates.CloseInstalled()
    assert closed == []
    clients[:] = [saved[0], _Client("Laptop", _Manifest("1.3.0"))]
    updates.CloseInstalled()
    updates.CloseInstalled()
    assert closed == [f"update:{REPO}"]


def test_NothingIsAnnouncedWhenEveryPcIsUpToDate(tmp_path):
    pushes = []
    updates = AutomatonUpdates(tmp_path, lambda: [_Client("Desk PC", _Manifest("1.3.0"))],
                               lambda repo, asset: _Release("1.3.0"), lambda title, body, tag: pushes.append(title),
                               _NoClose)
    updates.CheckOnce()
    assert pushes == []
    assert updates.Releases()[REPO]["version"] == "1.3.0"


def test_AManifestWithoutARepoIsNeverLookedUp(tmp_path):
    def Latest(repo, asset):
        raise AssertionError("looked up")

    updates = AutomatonUpdates(tmp_path, lambda: [_Client("Desk PC", _Manifest("1.2.3", repo=""))], Latest,
                               lambda title, body, tag: 0, _NoClose)
    updates.CheckOnce()
    assert updates.Releases() == {}


def test_AFailedLookupKeepsTheLastAnswer(tmp_path):
    answers = [_Release("1.3.0")]

    def Latest(repo, asset):
        if not answers:
            raise OSError("offline")
        return answers.pop()

    updates = AutomatonUpdates(tmp_path, lambda: [_Client("Desk PC", _Manifest("1.2.3"))], Latest,
                               lambda title, body, tag: 0, _NoClose)
    updates.CheckOnce()
    updates.CheckOnce()
    assert updates.Releases()[REPO]["version"] == "1.3.0"


def test_RouteListsTheReleasesFound(tmp_path):
    app = CreateApp(ServerConfig(), tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush, ping=NoPing,
                    inContainer=False, automatonRelease=lambda repo, asset: _Release("1.3.0"))
    with TestClient(app) as testClient:
        context = app.state.context
        context.registry.Connect("pc1", "Desk PC", "0.66.172")
        context.registry.SetAutomatons("pc1", [{"id": "Fake-Automaton", "status": "ready",
                                                "manifest": _Manifest("1.2.3")}])
        context.automatonUpdates.CheckOnce()
        releases = LogIn(testClient).get("/api/automaton-updates").json()["releases"]
    assert releases == {REPO: {"version": "1.3.0", "url": "https://example.invalid/1.3.0"}}
