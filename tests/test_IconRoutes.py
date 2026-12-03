"""The stored icon value, the SVG rendering and the /api/icons routes."""

from __future__ import annotations

import pytest
from FakeIconRegistry import FakeRegistry

from automaton_manager.icons import IconStore, IconSvg, LibrarySync
from automaton_manager.icons.IconValue import CleanIcon


@pytest.mark.parametrize(("given", "stored"), [
    ("mdi:sword", "mdi:sword"),
    ("  MDI:Sword-Off ", "mdi:sword-off"),
    ("streamline-color:warning-triangle-flat", "streamline-color:warning-triangle-flat"),
    ("emoji:1f600", "emoji:1f600"),
    ("emoji:1f469-200d-1f467", "emoji:1f469-200d-1f467"),
    ("emoji:110000", ""),
    ("emoji:1234567", ""),
    ("emoji:zz", ""),
    ("mdi:", ""),
    ("sword", ""),
    ("a:b:c", ""),
    ('mdi:x" onload="y', ""),
    ("", ""),
    (None, ""),
])
def test_CleanIconKeepsOnlyAValidStoredValue(given, stored):
    assert CleanIcon(given) == stored


def test_ARenderedIconUsesThePackBoxAndAppliesRotationAndFlips():
    svg = IconSvg.RenderSvg({"body": "<path/>"}, (24, 24))
    assert 'viewBox="0 0 24 24"' in svg
    turned = IconSvg.RenderSvg({"body": "<path/>", "width": 20, "height": 10, "rotate": 1, "hFlip": True}, (24, 24))
    assert 'viewBox="5 -5 10 20"' in turned
    assert "rotate(90 10 5)" in turned
    assert "scale(-1 1)" in turned


@pytest.mark.parametrize("body", ["<script>x</script>", "<path onclick='x'/>", "<a href='https://evil'/>",
                                  "<foreignObject/>", "<!-- c -->"])
def test_AnUnsafeBodyIsNotRendered(body):
    assert IconSvg.RenderSvg({"body": body}, (24, 24)) is None


@pytest.fixture
def synced(client, tmp_path):
    registry = FakeRegistry()
    registry.Pack("mdi", "1.0.0", {"sword": {"body": "<path d='s'/>"}, "bad": {"body": "<script/>"}},
                  {"blade": {"parent": "sword"}})
    LibrarySync.Sync(IconStore.LibraryDir(tmp_path / "data"), registry)
    return client


def test_StatusSaysWhenTheLibraryIsNotThereYet(client):
    body = client.get("/api/icons/status").json()
    assert (body["ready"], body["packs"], body["due"], body["scheduled"]) == (False, 0, True, True)


def test_StatusSaysWhenTheLibraryIsReady(synced):
    body = synced.get("/api/icons/status").json()
    assert (body["ready"], body["packs"], body["due"]) == (True, 3, False)


def test_PacksListEveryStoredPack(synced):
    assert set(synced.get("/api/icons/packs").json()) == {"mdi", "tabler", "emoji"}


def test_APackListsItsNames(synced):
    assert synced.get("/api/icons/pack/tabler").json() == {"prefix": "tabler", "names": ["sword-off"]}


def test_SearchFindsByWordAndHonoursThePackAndLimit(synced):
    assert synced.get("/api/icons/search", params={"query": "sword"}).json() == {
        "icons": ["mdi:sword", "tabler:sword-off"]}
    assert synced.get("/api/icons/search", params={"query": "sword", "prefix": "tabler"}).json() == {
        "icons": ["tabler:sword-off"]}
    assert synced.get("/api/icons/search", params={"query": "sword", "limit": 0}).status_code == 422


def test_AnIconIsServedAsASandboxedSvg(synced):
    response = synced.get("/api/icons/svg/mdi/sword")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert "sandbox" in response.headers["content-security-policy"]
    assert "<path d='s'/>" in response.text


def test_AnAliasIsServedThroughItsParent(synced):
    assert "<path d='s'/>" in synced.get("/api/icons/svg/mdi/blade").text


@pytest.mark.parametrize("path", ["mdi/nope", "nope/sword", "mdi/bad", "emoji/1f600", "MDI/sword"])
def test_AnUnknownOrUnsafeIconIs404(synced, path):
    assert synced.get(f"/api/icons/svg/{path}").status_code == 404
