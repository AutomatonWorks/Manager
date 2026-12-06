"""The guided tours' record: each login user's finished or skipped tours, kept in server.json so a tour shows once on
any device, and only known tours can be marked."""

from conftest import OFFLINE_SOURCES, LogIn, OfflineIcons, OfflinePages, OfflinePush
from fastapi.testclient import TestClient

from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig


def test_ATourMarkedSeenStaysSeenAfterARestart(client, tmp_path):
    assert client.get("/api/tours").json() == {"seen": []}
    assert client.put("/api/tours/multiAccount").json() == {"seen": ["multiAccount"]}
    assert client.put("/api/tours/multiAccount").json() == {"seen": ["multiAccount"]}
    restarted = CreateApp(ServerConfig.Load(tmp_path / "data"), tmp_path / "data", webDir=tmp_path / "no-web",
                          calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons, pageFetcher=OfflinePages,
                          pushPost=OfflinePush)
    with TestClient(restarted) as again:
        LogIn(again)
        assert again.get("/api/tours").json() == {"seen": ["multiAccount"]}


def test_AnUnknownTourIsRefused(client):
    assert client.put("/api/tours/everything").status_code == 404
    assert client.get("/api/tours").json() == {"seen": []}


def test_ToursNeedALogin(client):
    client.cookies.clear()
    assert client.get("/api/tours").status_code == 401
