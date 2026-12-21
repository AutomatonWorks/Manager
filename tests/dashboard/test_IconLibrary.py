"""The icon library: the npm sync against a fake registry, the queries, and the weekly updater."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from unittest import mock

import pytest
from FakeIconRegistry import REG, FakeRegistry

from automaton_manager.icons import IconQuery, IconStore, IconUpdater, LibrarySync, NpmSource


@pytest.fixture
def registry() -> FakeRegistry:
    return FakeRegistry()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return IconStore.LibraryDir(tmp_path)


def _Packs(root: Path) -> set[str]:
    return set(IconQuery.Collections(root))


def _Tarball(registry: FakeRegistry, package: str, version: str) -> str:
    return f"{REG}/{package}/-/{version}.tgz"


def test_FirstSyncStoresEveryVisiblePackAndTheEmoji(registry, root):
    LibrarySync.Sync(root, registry)
    assert _Packs(root) == {"mdi", "tabler", "emoji"}
    assert IconQuery.Collections(root)["mdi"]["name"] == "Material Design Icons"


def test_NothingButTwoManifestsWhenTheReleaseIsUnchanged(registry, root):
    LibrarySync.Sync(root, registry)
    registry.asked.clear()
    LibrarySync.Sync(root, registry)
    assert registry.asked == [f"{REG}/{NpmSource.EMOJI_PACKAGE}/latest", f"{REG}/{NpmSource.RELEASE_PACKAGE}/latest"]


def test_ANewReleaseDownloadsOnlyThePacksThatChanged(registry, root):
    LibrarySync.Sync(root, registry)
    registry.Release("1.0.1")
    registry.Pack("tabler", "1.0.1", {"sword-off": {"body": "<path/>"}, "gift": {"body": "<path/>"}})
    registry.asked.clear()
    LibrarySync.Sync(root, registry)
    assert registry.Downloads() == [_Tarball(registry, NpmSource.COLLECTIONS_PACKAGE, "1.0.1"),
                                    _Tarball(registry, NpmSource.PACK_PACKAGE + "tabler", "1.0.1")]
    assert IconQuery.Search(root, "gift", 5) == ["tabler:gift"]


def test_AnInterruptedSyncResumesWithoutRedownloading(registry, root):
    del registry.answers[_Tarball(registry, NpmSource.PACK_PACKAGE + "tabler", "1.0.0")]
    with pytest.raises(RuntimeError):
        LibrarySync.Sync(root, registry)
    assert IconQuery.Search(root, "sword", 5, "mdi") == ["mdi:sword"]
    assert LibrarySync.Due(root)
    registry.Pack("tabler", "1.0.0", {"sword-off": {"body": "<path/>"}})
    registry.asked.clear()
    LibrarySync.Sync(root, registry)
    assert registry.Downloads() == [_Tarball(registry, NpmSource.COLLECTIONS_PACKAGE, "1.0.0"),
                                    _Tarball(registry, NpmSource.PACK_PACKAGE + "tabler", "1.0.0")]
    registry.asked.clear()
    LibrarySync.Sync(root, registry)
    assert registry.Downloads() == []


def test_AFailedPackDoesNotStopTheOthers(registry, root):
    del registry.answers[_Tarball(registry, NpmSource.PACK_PACKAGE + "mdi", "1.0.0")]
    with pytest.raises(RuntimeError, match="mdi"):
        LibrarySync.Sync(root, registry)
    assert IconQuery.Search(root, "sword-off", 5) == ["tabler:sword-off"]


def test_EveryPackGetsThroughASingleWorker(registry, root):
    with mock.patch.object(LibrarySync, "DOWNLOAD_WORKERS", 1):
        LibrarySync.Sync(root, registry)
    assert _Packs(root) == {"mdi", "tabler", "emoji"}


def test_APackWithoutAnNpmPackageIsSkipped(registry, root):
    registry.answers[f"{REG}/{NpmSource.PACK_PACKAGE}tabler/latest"] = None
    LibrarySync.Sync(root, registry)
    assert "tabler" not in _Packs(root)


def test_OfflineKeepsWhatIsStored(registry, root):
    LibrarySync.Sync(root, registry)
    registry.answers.clear()
    with pytest.raises(OSError, match="unreachable"):
        LibrarySync.Sync(root, registry)
    assert IconQuery.Search(root, "sword", 5, "mdi") == ["mdi:sword"]


def test_ALibraryNeverDownloadedIsDue(root):
    assert LibrarySync.Due(root)


def test_ASyncedLibraryIsDueAgainAfterAWeek(registry, root):
    LibrarySync.Sync(root, registry)
    assert not LibrarySync.Due(root)
    with mock.patch.object(LibrarySync.time, "time", return_value=time.time() + LibrarySync.UPDATE_EVERY + 1):
        assert LibrarySync.Due(root)
        LibrarySync.Sync(root, registry)
        assert not LibrarySync.Due(root)


def _RaceReaders(racing: Path) -> list[Exception]:
    gate = threading.Barrier(8)
    errors: list[Exception] = []

    def Reader():
        gate.wait()
        try:
            IconQuery.Collections(racing)
        except sqlite3.OperationalError as error:
            errors.append(error)

    threads = [threading.Thread(target=Reader) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return errors


def test_FirstConnectionsRacingOnANewLibraryAreNotLockedOut(tmp_path):
    for attempt in range(10):
        assert _RaceReaders(IconStore.LibraryDir(tmp_path / f"race{attempt}")) == []


def test_TheUpdaterDownloadsAsSoonAsItStartsAndReportsStatus(registry, tmp_path):
    updater = IconUpdater.StartWeeklySync(tmp_path, registry)
    root = IconStore.LibraryDir(tmp_path)
    deadline = time.time() + 5
    while LibrarySync.Due(root) and (time.time() < deadline):
        time.sleep(0.05)
    status = IconUpdater.Status(root)
    updater.Stop()
    assert (status["ready"], status["packs"], status["scheduled"], status["lastError"]) == (True, 3, True, "")


def test_AFailedUpdaterRunIsReportedInTheStatus(registry, tmp_path):
    registry.answers.clear()
    updater = IconUpdater.StartWeeklySync(tmp_path, registry)
    root = IconStore.LibraryDir(tmp_path)
    deadline = time.time() + 5
    while (IconUpdater.Status(root)["lastError"] == "") and (time.time() < deadline):
        time.sleep(0.05)
    status = IconUpdater.Status(root)
    updater.Stop()
    assert (status["ready"], "unreachable" in status["lastError"]) == (False, True)


def test_StoppingTheUpdaterWaitsForItsRunInProgress(registry, tmp_path):
    updater = IconUpdater.StartWeeklySync(tmp_path, registry)
    updater.Stop()
    assert not updater.is_alive()


class TestQueries:
    @pytest.fixture(autouse=True)
    def synced(self, registry, root):
        LibrarySync.Sync(root, registry)

    def test_PackNamesLeaveOutHiddenIconsAndAliases(self, root):
        assert IconQuery.PackNames(root, "mdi") == ["shield", "sword"]

    def test_EmojiAreNamedByCodepointsInUnicodeOrder(self, root):
        assert IconQuery.PackNames(root, "emoji") == ["1f600", "2764-fe0f"]

    def test_SearchNeedsEveryWordAndPutsShortNamesFirst(self, root):
        assert IconQuery.Search(root, "sword", 10) == ["mdi:sword", "tabler:sword-off"]
        assert IconQuery.Search(root, "off sword", 10) == ["tabler:sword-off"]
        assert IconQuery.Search(root, "sword", 10, "tabler") == ["tabler:sword-off"]
        assert IconQuery.Search(root, "sword", 1) == ["mdi:sword"]

    def test_SearchSkipsHiddenIconsAndAliases(self, root):
        assert IconQuery.Search(root, "old", 10) == []
        assert IconQuery.Search(root, "blade", 10) == []

    def test_EmojiAreFoundByTheirUnicodeName(self, root):
        assert IconQuery.Search(root, "Heart", 10) == ["emoji:2764-fe0f"]

    def test_AQueryWithNoWordsFindsNothing(self, root):
        assert IconQuery.Search(root, " - ", 10) == []

    def test_AnAliasResolvesThroughItsWholeParentChain(self, root):
        icon, size = IconQuery.LoadIcon(root, "mdi", "knife")
        assert (icon["body"], icon["rotate"], size) == ("<path d='s'/>", 1, (24, 24))

    def test_AnUnknownIconIsNone(self, root):
        assert IconQuery.LoadIcon(root, "mdi", "nope") is None
        assert IconQuery.LoadIcon(root, "nope", "sword") is None

    def test_IconsComeBackFromEveryChunk(self, registry, root):
        with mock.patch.object(IconStore, "CHUNK_SIZE", 1):
            registry.Release("1.0.1")
            registry.Pack("mdi", "1.0.1", {name: {"body": name} for name in ("a", "b", "c")})
            LibrarySync.Sync(root, registry)
        bodies = {name: IconQuery.LoadIcon(root, "mdi", name)[0]["body"] for name in ("a", "b", "c")}
        assert bodies == {"a": "a", "b": "b", "c": "c"}
