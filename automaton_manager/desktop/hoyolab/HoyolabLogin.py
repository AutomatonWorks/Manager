"""Interactive HoYoLAB login (Ultra's api/hoyo_login.py): opens the user's own browser (Brave, Chrome or Edge) on a
throwaway profile, lets them sign in and clear any captcha at their own pace, then reads the session cookie over the
DevTools protocol.

Runs in a background thread. There is NO timeout: the poll loop waits until the ltoken_v2/ltuid_v2 cookies appear,
the user closes the window, or the caller cancels. Each login captures one HoYoLAB account (its own bound game
UIDs), so users who split games across accounts log in once per account.
"""

from __future__ import annotations

import contextlib
import ctypes
import json
import logging
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import ClientConnection, connect

from automaton_manager.desktop.hoyolab.BrowserFinder import FindChromium
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi

log = logging.getLogger("automaton_manager.desktop")

LOGIN_URL = "https://www.hoyolab.com/home"
POLL_SECONDS = 1.5
# for a starting browser to open its DevTools port
DEVTOOLS_TIMEOUT_SECONDS = 30
# for the browser to answer one DevTools request
REPLY_TIMEOUT_SECONDS = 15
CLOSE_TIMEOUT_SECONDS = 10
# Chromium started by an admin process hands itself over to an unelevated copy through the shell and exits 0, so the
# login lost its browser; this keeps it as the process the login started
DO_NOT_DE_ELEVATE = "--do-not-de-elevate"
LOOPBACK = "127.0.0.1"


class LoginUnavailable(RuntimeError):
    """No browser to log in with."""


def CaptureAccount(cancel: threading.Event, status: Callable[[str], None]) -> dict | None:
    """Opens the login browser and returns {ltoken_v2, ltuid_v2, uids} once the user is signed in, or None if they
    cancelled or closed the window. status takes a short progress line for the UI. LoginUnavailable when no supported
    browser is installed."""
    exe = FindChromium()
    if exe is None:
        raise LoginUnavailable("Logging in to HoYoLAB needs Brave, Chrome or Edge.")

    with tempfile.TemporaryDirectory(prefix="hoyolab-login-", ignore_cleanup_errors=True) as profile:
        browser = _StartBrowser([
            str(exe), f"--user-data-dir={profile}", "--remote-debugging-port=0",
            "--no-first-run", "--no-default-browser-check", DO_NOT_DE_ELEVATE, LOGIN_URL,
        ])
        url = None
        try:
            url = _DevtoolsUrl(Path(profile), browser, cancel)
            if url is None:
                return None
            status("Browser open. Click Login, sign in and solve any captcha - "
                   "this closes by itself once you're in.")
            with connect(url, max_size=None) as cdp:
                jar = _WaitForSession(cdp, cancel)
                if jar is None:
                    return None
                status("Signed in. Reading your bound games...")
                return _Account(jar["ltoken_v2"], jar["ltuid_v2"])
        finally:
            _Close(browser, url)


def _StartBrowser(command: list[str]) -> subprocess.Popen:
    """The frozen exe points the DLL search at its own unpack folder, and a child inherits that; PyInstaller's advice
    for starting outside programs is to reset it around the launch."""
    frozenDlls = getattr(sys, "_MEIPASS", None)
    if frozenDlls is None:
        return subprocess.Popen(command)
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        return subprocess.Popen(command)
    finally:
        ctypes.windll.kernel32.SetDllDirectoryW(frozenDlls)


def _Account(ltoken: str, ltuid: str) -> dict:
    account = {"ltoken_v2": ltoken, "ltuid_v2": ltuid}
    try:
        cards = HoyolabApi().RecordCards(account)
        uids = {game: card["game_role_id"] for game, card in cards.items()}
    except Exception:
        uids = {}
    return {**account, "uids": uids}


def _DevtoolsUrl(profile: Path, browser: subprocess.Popen, cancel: threading.Event) -> str | None:
    """The browser writes its port and endpoint path to DevToolsActivePort in the profile once it listens. None if
    the user gave up first."""
    marker = profile / "DevToolsActivePort"
    deadline = time.monotonic() + DEVTOOLS_TIMEOUT_SECONDS
    while (not cancel.is_set()) and (browser.poll() is None):
        try:
            lines = marker.read_text(encoding="utf-8").split()
        except OSError:
            lines = []
        if len(lines) >= 2:
            return f"ws://{LOOPBACK}:{lines[0]}{lines[1]}"
        if time.monotonic() > deadline:
            raise RuntimeError("The login browser didn't start. Try again.")
        time.sleep(0.2)
    if (not cancel.is_set()) and (browser.returncode is not None):
        log.warning("the login browser exited with code %s before it was ready", browser.returncode)
        raise RuntimeError("The login browser closed right away. Try again.")
    return None


def _WaitForSession(cdp: ClientConnection, cancel: threading.Event) -> dict | None:
    """Polls the cookie jar until both session cookies are there. None when the user closes the browser or the
    caller cancels."""
    requestId = 0
    while not cancel.wait(POLL_SECONDS):
        requestId += 1
        try:
            cdp.send(json.dumps({"id": requestId, "method": "Storage.getCookies"}))
            reply = {}
            while reply.get("id") != requestId:
                reply = json.loads(cdp.recv(timeout=REPLY_TIMEOUT_SECONDS))
        except ConnectionClosed:
            return None
        except TimeoutError:
            raise RuntimeError("The login browser stopped responding. Try again.") from None
        jar = {cookie["name"]: cookie["value"] for cookie in reply.get("result", {}).get("cookies", [])}
        if jar.get("ltoken_v2") and jar.get("ltuid_v2"):
            return jar
    return None


def _Close(browser: subprocess.Popen, url: str | None) -> None:
    """Asks the browser to quit so the profile folder is released, then makes sure it did. One that never opened its
    DevTools port can only be killed."""
    if (url is not None) and (browser.poll() is None):
        with contextlib.suppress(Exception):
            with connect(url, open_timeout=5) as cdp:
                cdp.send(json.dumps({"id": 1, "method": "Browser.close"}))
            browser.wait(CLOSE_TIMEOUT_SECONDS)
    if browser.poll() is None:
        browser.kill()
    browser.wait()
