"""The HoYoLAB login when the browser it opens dies at once: an error with the exit code, never a silent nothing."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the login opens a Windows browser")


def DeadBrowser(_command: list[str]) -> SimpleNamespace:
    """A Popen whose browser has already exited with code 21."""
    browser = SimpleNamespace(returncode=21)
    browser.poll = lambda: browser.returncode
    browser.wait = lambda _timeout=None: browser.returncode
    browser.kill = lambda: None
    return browser


def test_ABrowserThatClosesAtOnceIsReportedWithItsExitCode(monkeypatch) -> None:
    from automaton_manager.desktop.hoyolab import HoyolabLogin

    monkeypatch.setattr(HoyolabLogin, "FindChromium", lambda: Path("brave.exe"))
    monkeypatch.setattr(HoyolabLogin.subprocess, "Popen", DeadBrowser)
    with pytest.raises(RuntimeError, match=r"closed before the login page opened \(exit code 21\)"):
        HoyolabLogin.CaptureAccount(threading.Event(), lambda _message: None)


def test_CancellingBeforeTheBrowserIsReadyIsNotAnError(monkeypatch) -> None:
    from automaton_manager.desktop.hoyolab import HoyolabLogin

    cancel = threading.Event()
    cancel.set()
    monkeypatch.setattr(HoyolabLogin, "FindChromium", lambda: Path("brave.exe"))
    monkeypatch.setattr(HoyolabLogin.subprocess, "Popen", DeadBrowser)
    assert HoyolabLogin.CaptureAccount(cancel, lambda _message: None) is None
