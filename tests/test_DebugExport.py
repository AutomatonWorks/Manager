"""Settings > Debug: the Ennead export hands back each visible game's raw payload, or the fetch error."""

from conftest import LogIn, OfflineIcons, OfflinePages
from FakeCalendarSources import EnneadPayload, FakeSources
from fastapi.testclient import TestClient

from automaton_manager.server.App import CreateApp


def test_EnneadExportIsRawPerVisibleGame(serverConfig, tmp_path):
    payload = EnneadPayload()
    fakes = FakeSources(ennead={"zzz": payload})
    serverConfig.games["hsr"]["enabled"] = False
    app = CreateApp(serverConfig, tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=fakes.Sources(),
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages)
    with TestClient(app) as client:
        LogIn(client)
        export = client.get("/api/debug/ennead_export").json()
    assert set(export) == {"genshin", "zzz"}
    assert export["zzz"] == payload
    assert "no fake ennead data" in export["genshin"]["error"]
