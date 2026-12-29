"""Settings > Links: the /api/links routes, favicon discovery and the manager's own copy of each favicon, against a
fake web that never touches the network."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import OFFLINE_SOURCES, LogIn, OfflineIcons
from fastapi.testclient import TestClient

from automaton_manager.headerlinks import FaviconProbe, LinkIconCache
from automaton_manager.headerlinks.LinkIconFill import IconFiller
from automaton_manager.headerlinks.PageFetch import FetchedPage, FetchPage
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
ICO = b"\x00\x00\x01\x00" + b"\x00" * 16


class FakeWeb:
    """Stands in for PageFetch.FetchPage: a URL missing from `pages` answers like an unreachable site."""

    def __init__(self) -> None:
        self.pages: dict[str, FetchedPage] = {}
        self.asked: list[str] = []

    def Serve(self, url: str, body: bytes, contentType: str) -> None:
        self.pages[url] = FetchedPage(body, contentType)

    def __call__(self, url: str, limit: int) -> FetchedPage | None:
        self.asked.append(url)
        return self.pages.get(url)


def _Client(tmp_path: Path, web: FakeWeb, config: ServerConfig | None = None) -> TestClient:
    # no `with`: the lifespan (icon sync, calendar poller) is not needed here
    return LogIn(TestClient(CreateApp(config or ServerConfig(), tmp_path / "data", webDir=tmp_path / "no-web",
                                calendarSources=OFFLINE_SOURCES, iconFetcher=OfflineIcons, pageFetcher=web)))


def _Link(**fields: object) -> dict:
    return {"name": "Wiki", "url": "https://wiki.example/", "favicon": "", "type": "information", **fields}


def test_AddingALinkStoresItAndServesItsFaviconFromTheManager(tmp_path):
    web = FakeWeb()
    web.Serve("https://wiki.example/icon.png", PNG, "image/png")
    client = _Client(tmp_path, web)
    added = client.post("/api/links", json=_Link(favicon="https://wiki.example/icon.png")).json()
    assert added["icon"].startswith(f"/api/links/{added['id']}/icon?v=")
    listed = client.get("/api/links").json()
    assert [link["id"] for link in listed["links"]] == [added["id"]]
    assert listed["links"][0]["gameLinks"] == {}
    assert listed["types"]["pull_tracker"] == "Pull tracker"
    assert listed["defaultType"] == "information"
    icon = client.get(f"/api/links/{added['id']}/icon")
    assert icon.content == PNG
    assert icon.headers["content-type"] == "image/png"
    assert "sandbox" in icon.headers["content-security-policy"]
    assert ServerConfig.Load(tmp_path / "data").customLinks[0]["name"] == "Wiki"


def test_AFaviconIsFoundFromThePagesOwnLinkTags(tmp_path):
    web = FakeWeb()
    web.Serve("https://wiki.example/", b'<link rel="icon" href="/i.ico"><link rel="apple-touch-icon" href="/a.png">',
              "text/html")
    web.Serve("https://wiki.example/a.png", PNG, "image/png")
    web.Serve("https://wiki.example/i.ico", ICO, "image/x-icon")
    added = _Client(tmp_path, web).post("/api/links", json=_Link()).json()
    assert added["favicon"] == "https://wiki.example/a.png"


def test_WithoutTagsTheCommonPathsAreTriedAndASoftNotFoundIsNoImage(tmp_path):
    web = FakeWeb()
    # an SPA answering every path with its homepage
    web.Serve("https://wiki.example/favicon.ico", b"<html></html>", "text/html")
    web.Serve("https://wiki.example/favicon.png", b"<html></html>", "text/html")
    web.Serve("https://wiki.example/apple-touch-icon.png", PNG, "image/png")
    assert FaviconProbe.FindFavicon(web, "https://wiki.example/page") == "https://wiki.example/apple-touch-icon.png"
    web = FakeWeb()
    web.Serve("https://wiki.example/favicon.ico", ICO, "application/octet-stream")
    assert FaviconProbe.FindFavicon(web, "https://wiki.example/") == "https://wiki.example/favicon.ico"


def test_ALinkWithNoFindableFaviconIsRefused(tmp_path):
    response = _Client(tmp_path, FakeWeb()).post("/api/links", json=_Link())
    assert response.status_code == 422
    assert "favicon" in response.json()["detail"]


def test_PerGameLinksAloneAreEnoughAndProbeTheFirstOne(tmp_path):
    web = FakeWeb()
    web.Serve("https://tracker.example/favicon.ico", ICO, "image/x-icon")
    added = _Client(tmp_path, web).post(
        "/api/links", json=_Link(url="", type="pull_tracker", gameLinks={"zzz": "https://tracker.example/zzz"})).json()
    assert added["gameLinks"] == {"zzz": "https://tracker.example/zzz"}
    assert added["favicon"] == "https://tracker.example/favicon.ico"


@pytest.mark.parametrize("fields", [
    {"url": "javascript:alert(1)"},
    {"url": "file:///etc/passwd", "favicon": "https://x.example/i.png"},
    {"favicon": "file:///C:/secret.png"},
    {"gameLinks": {"zzz": "ftp://x.example/"}},
    {"url": "", "gameLinks": {}},
    {"name": ""},
    {"type": "nonsense"},
])
def test_BadLinksAreRefused(tmp_path, fields):
    client = _Client(tmp_path, FakeWeb())
    assert client.post("/api/links", json=_Link(**fields)).status_code == 422
    assert client.get("/api/links").json()["links"] == []


def test_EditingALinkReplacesItAndFetchesItsIconAgain(tmp_path):
    web = FakeWeb()
    web.Serve("https://wiki.example/old.png", PNG, "image/png")
    web.Serve("https://wiki.example/new.ico", ICO, "image/x-icon")
    client = _Client(tmp_path, web)
    linkId = client.post("/api/links", json=_Link(favicon="https://wiki.example/old.png")).json()["id"]
    edited = client.put(f"/api/links/{linkId}", json=_Link(name="Renamed", favicon="https://wiki.example/new.ico"))
    assert edited.json()["name"] == "Renamed"
    assert client.get(f"/api/links/{linkId}/icon").content == ICO
    assert client.put("/api/links/nope", json=_Link(favicon="https://wiki.example/new.ico")).status_code == 404


def test_OrderMovesLinksIgnoresUnknownIdsAndKeepsLeftOutOnes(tmp_path):
    web = FakeWeb()
    client = _Client(tmp_path, web)
    ids = [client.post("/api/links", json=_Link(name=name, favicon="https://x.example/i.png")).json()["id"]
           for name in ("A", "B", "C")]
    reordered = client.put("/api/links/order", json={"order": [ids[2], "ghost", ids[0], ids[2]]}).json()["links"]
    assert [link["id"] for link in reordered] == [ids[2], ids[0], ids[1]]
    assert [link["name"] for link in client.get("/api/links").json()["links"]] == ["C", "A", "B"]


def test_DeletingALinkDropsItsIcon(tmp_path):
    web = FakeWeb()
    web.Serve("https://wiki.example/icon.png", PNG, "image/png")
    client = _Client(tmp_path, web)
    linkId = client.post("/api/links", json=_Link(favicon="https://wiki.example/icon.png")).json()["id"]
    assert client.delete(f"/api/links/{linkId}").json() == {"ok": True}
    assert client.get("/api/links").json()["links"] == []
    assert client.get(f"/api/links/{linkId}/icon").status_code == 404
    assert LinkIconCache.CachedIcon(tmp_path / "data", linkId) is None


def test_IconSettingsAreClampedAndSaved(tmp_path):
    client = _Client(tmp_path, FakeWeb())
    assert client.get("/api/links/settings").json() == {"size": 20, "noteSize": 32, "restyle": True}
    assert client.put("/api/links/settings", json={"size": 500, "noteSize": 500, "restyle": False}).json() == {
        "size": 64, "noteSize": 64, "restyle": False}
    assert client.put("/api/links/settings", json={"size": 1, "noteSize": 24, "restyle": True}).json()["size"] == 10
    saved = ServerConfig.Load(tmp_path / "data")
    assert (saved.linkIconSize, saved.noteLinkIconSize, saved.linkIconRestyle) == (10, 24, True)


def test_AMissingCopyIsFetchedInTheBackgroundAndAFailureBacksOff(tmp_path):
    web = FakeWeb()
    dataDir = tmp_path / "data"
    filler = IconFiller(dataDir, web)
    links = [{"id": "aa11", "favicon": "https://x.example/a.png"}, {"id": "bb22", "favicon": "https://down.example/b"}]
    web.Serve("https://x.example/a.png", PNG, "image/png")
    filler.FillMissing(links).join()
    assert LinkIconCache.CachedIcon(dataDir, "aa11").read_bytes() == PNG
    assert LinkIconCache.CachedIcon(dataDir, "bb22") is None
    # the cached one is done and the failed one waits out its back-off
    assert filler.FillMissing(links) is None


def test_TheIconRouteNeverLeavesTheIconFolder(tmp_path):
    client = _Client(tmp_path, FakeWeb())
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "server.json").write_text("{}", encoding="utf-8")
    for linkId in ("*", "..%5Cserver", "server"):
        assert client.get(f"/api/links/{linkId}/icon").status_code == 404


def test_TheRealFetchRefusesAnythingButHttp():
    assert FetchPage("file:///C:/Windows/win.ini", 1000) is None
    assert FetchPage("ftp://example.invalid/", 1000) is None
