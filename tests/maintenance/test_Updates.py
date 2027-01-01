import hashlib
import io
import time

import pytest
from conftest import OFFLINE_SOURCES, LogIn, NoPing, OfflineIcons, OfflinePages, OfflinePush
from fastapi.testclient import TestClient

from automaton_manager import VERSION
from automaton_manager.server.App import CreateApp
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.updates import ExeSwap, Published, Versions
from automaton_manager.updates.ExeUpdater import DOWNLOADING, FAILED, ExeUpdater
from automaton_manager.updates.Published import Release
from automaton_manager.updates.ServerUpdates import ServerUpdates

NEWER = "99.0.0"
EXE_BYTES = b"new exe"


def _Release(version=NEWER, data=EXE_BYTES, digest=None):
    if digest is None:
        digest = f"sha256:{hashlib.sha256(data).hexdigest()}"
    return Release(version, "https://example.invalid/release", "https://example.invalid/exe", len(data), digest)


def _NoClose(tags):
    raise AssertionError(f"closed {tags}")


def test_VersionsCompareNumberByNumber():
    assert Versions.IsNewer("0.66.160", "0.66.151")
    assert Versions.IsNewer("v0.67.0", "0.66.999")
    assert not Versions.IsNewer("0.66.151", "0.66.151")
    assert not Versions.IsNewer("latest", "0.66.151")
    assert Versions.Newest(["latest", "0.66.9", "0.66.151", "0.66.20"]) == "0.66.151"
    assert Versions.Newest(["latest"]) is None


def test_LatestImageIsTheHighestVersionTag():
    def Fetch(url, headers):
        if "token" in url:
            return {"token": "anonymous"}
        assert headers["Authorization"] == "Bearer anonymous"
        return {"tags": ["latest", "0.66.150", "0.66.151", "0.66.99"]}

    assert Published.LatestImage(Fetch) == "0.66.151"


def test_LatestReleaseFindsTheExe():
    def Fetch(url, headers):
        return {"tag_name": "v0.66.160", "html_url": "page",
                "assets": [{"name": "other.zip"},
                           {"name": "AutomatonManager.exe", "browser_download_url": "exe", "size": 5,
                            "digest": "sha256:ab"}]}

    assert Published.LatestRelease(Fetch) == Release("0.66.160", "page", "exe", 5, "sha256:ab")


def test_ServerAnnouncesANewImageOnce(tmp_path):
    pushes = []
    updates = ServerUpdates(tmp_path, lambda: NEWER, lambda title, body, tag: pushes.append(title), _NoClose,
                            inContainer=True)
    updates.CheckOnce()
    updates.CheckOnce()
    assert len(pushes) == 1
    # a restart reads what was announced
    ServerUpdates(tmp_path, lambda: NEWER, lambda title, body, tag: pushes.append(title), _NoClose,
                  inContainer=True).CheckOnce()
    assert len(pushes) == 1
    assert updates.State() == {"current": VERSION, "latest": NEWER, "available": True, "kind": "image"}


def test_TheImageAnnouncementIsClosedOnceTheServerRunsIt(tmp_path, monkeypatch):
    closed = []

    def Server():
        return ServerUpdates(tmp_path, lambda: NEWER, lambda title, body, tag: 1, closed.extend, inContainer=True)

    Server().CheckOnce()
    Server().CheckOnce()
    assert closed == []
    monkeypatch.setattr("automaton_manager.updates.ServerUpdates.VERSION", NEWER)
    Server().CheckOnce()
    Server().CheckOnce()
    assert closed == ["update:manager"]


def test_AFailedImageLookupKeepsTheLastAnswer(tmp_path):
    answers = [NEWER]

    def Latest():
        if not answers:
            raise OSError("offline")
        return answers.pop()

    updates = ServerUpdates(tmp_path, Latest, lambda title, body, tag: 0, _NoClose, inContainer=True)
    updates.CheckOnce()
    updates.CheckOnce()
    assert updates.State()["latest"] == NEWER


def test_UpdateRouteOutsideAContainerHasNothing(tmp_path):
    app = CreateApp(ServerConfig(), tmp_path / "data", webDir=tmp_path / "no-web", calendarSources=OFFLINE_SOURCES,
                    iconFetcher=OfflineIcons, pageFetcher=OfflinePages, pushPost=OfflinePush, ping=NoPing,
                    inContainer=False)
    with TestClient(app) as testClient:
        state = LogIn(testClient).get("/api/update").json()
    assert state == {"current": VERSION, "latest": None, "available": False, "kind": "none"}


def test_NotTheExeChecksNothing():
    updater = ExeUpdater(None, latestRelease=lambda: pytest.fail("must not check"))
    assert updater.Check() is None
    assert updater.Report() is None
    assert updater.StartInstall()["ok"] is False


def test_InstallDownloadsThenHandsTheFileOver(tmp_path):
    exe = tmp_path / "AutomatonManager.exe"
    ready = []
    updater = ExeUpdater(exe, latestRelease=_Release, download=lambda release, target: target.write_bytes(EXE_BYTES))
    updater.onReady = ready.append
    assert updater.Check().version == NEWER
    assert updater.Report() == {"available": NEWER, "state": "idle"}
    assert updater.StartInstall() == {"ok": True}
    _WaitUntil(lambda: ready)
    assert ready == [ExeSwap.DownloadPath(exe)]


def test_AFailedDownloadIsReported(tmp_path):
    def Broken(release, target):
        raise OSError("connection reset")

    updater = ExeUpdater(tmp_path / "AutomatonManager.exe", latestRelease=_Release, download=Broken)
    updater.Check()
    updater.StartInstall()
    _WaitUntil(lambda: updater.State()[0] != DOWNLOADING)
    report = updater.Report()
    assert report["state"] == FAILED
    assert "connection reset" in report["error"]


def test_AnOlderReleaseIsNoUpdate(tmp_path):
    updater = ExeUpdater(tmp_path / "AutomatonManager.exe", latestRelease=lambda: _Release(version="0.0.1"))
    assert updater.Check() is None


def test_AHandCheckSaysWhyTheLookupFailedAndKeepsTheLastAnswer(tmp_path):
    answers = [_Release()]

    def Latest():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    updater = ExeUpdater(tmp_path / "AutomatonManager.exe", latestRelease=Latest)
    assert updater.CheckOrRaise().version == NEWER
    answers.append(OSError("HTTP Error 503"))
    with pytest.raises(OSError, match="503"):
        updater.CheckOrRaise()
    assert updater.Available().version == NEWER


def test_DownloadRejectsAFileThatIsNotTheRelease(tmp_path):
    target = tmp_path / "exe.download"
    with pytest.raises(ValueError, match="does not match"):
        ExeSwap.Download(_Release(digest="sha256:00"), target, openUrl=lambda url: io.BytesIO(EXE_BYTES))
    assert not target.exists()
    ExeSwap.Download(_Release(), target, openUrl=lambda url: io.BytesIO(EXE_BYTES))
    assert target.read_bytes() == EXE_BYTES


def test_SwapKeepsTheOldExeAside(tmp_path):
    exe = tmp_path / "AutomatonManager.exe"
    exe.write_bytes(b"old")
    downloaded = ExeSwap.DownloadPath(exe)
    downloaded.write_bytes(b"new")
    ExeSwap.Swap(exe, downloaded)
    assert exe.read_bytes() == b"new"
    assert ExeSwap.OldPath(exe).read_bytes() == b"old"
    ExeSwap.RemoveOld(exe)
    assert not ExeSwap.OldPath(exe).exists()


def _WaitUntil(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.02)
