"""Settings > Debug: the Ennead and AutomatonWorks exports hand back each visible game's raw payload, or the fetch
error."""

from conftest import LogIn, OfflineIcons, OfflinePages
from FakeCalendarSources import EnneadPayload, FakeSources
from fastapi.testclient import TestClient

from automaton_manager.server.App import CreateApp


def _Export(serverConfig, tmp_path, fakes: FakeSources, path: str) -> dict:
    serverConfig.games["hsr"]["enabled"] = False
    app = CreateApp(serverConfig, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=fakes.Sources(),
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages)
    with TestClient(app) as client:
        LogIn(client)
        return client.get(path).json()


def test_EnneadExportIsRawPerVisibleGame(serverConfig, tmp_path):
    payload = EnneadPayload()
    export = _Export(serverConfig, tmp_path, FakeSources(ennead={"zzz": payload}), "/api/debug/ennead_export")
    assert set(export) == {"genshin", "zzz"}
    assert export["zzz"] == payload
    assert "no fake ennead data" in export["genshin"]["error"]


def test_AutomatonWorksExportIsRawPerVisibleGame(serverConfig, tmp_path):
    document = {"schema": 2, "events": []}
    export = _Export(serverConfig, tmp_path, FakeSources(automatonWorks={"zzz": document}),
                     "/api/debug/automatonworks_export")
    assert set(export) == {"genshin", "zzz"}
    assert export["zzz"] == document
    assert "no fake aw data" in export["genshin"]["error"]
