"""Replacing the running AutomatonManager.exe with a newer one (Windows).

A running exe cannot be overwritten but can be renamed: the new file is downloaded beside it, the running one becomes
<name>.old, the new one takes its name, and it is started with --after-update so it waits until this process has
fully exited (single-instance port, files) before it opens. The .old file goes at the next start.
"""

from __future__ import annotations

import ctypes
import hashlib
import logging
import os
import subprocess
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from automaton_manager.updates.Published import USER_AGENT, Release

DOWNLOAD_SUFFIX = ".download"
OLD_SUFFIX = ".old"
CHUNK_BYTES = 1 << 20
DOWNLOAD_TIMEOUT_SECONDS = 60
EXIT_WAIT_SECONDS = 30
# Windows process creation and access flags; subprocess refuses creation flags off Windows, where this never runs
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
SYNCHRONIZE = 0x00100000

log = logging.getLogger("automaton_manager.updates")

type OpenUrl = Callable[[str], BinaryIO]


def _Open(url: str) -> BinaryIO:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS)


def DownloadPath(exePath: Path) -> Path:
    return exePath.with_name(exePath.name + DOWNLOAD_SUFFIX)


def OldPath(exePath: Path) -> Path:
    return exePath.with_name(exePath.name + OLD_SUFFIX)


def Download(release: Release, target: Path, openUrl: OpenUrl = _Open) -> None:
    """Raises OSError (network, disk) or ValueError (the file is not the one the release lists); nothing is left
    behind on failure."""
    digest = hashlib.sha256()
    size = 0
    try:
        with openUrl(release.exeUrl) as response, target.open("wb") as output:
            while chunk := response.read(CHUNK_BYTES):
                digest.update(chunk)
                size += len(chunk)
                output.write(chunk)
        if size != release.exeSize:
            raise ValueError(f"the download stopped early ({size} of {release.exeSize} bytes)")
        if release.exeDigest and (release.exeDigest != f"sha256:{digest.hexdigest()}"):
            raise ValueError("the downloaded file does not match the release")
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def Swap(exePath: Path, downloaded: Path) -> None:
    """The downloaded exe takes the running one's name; on failure the running one keeps it."""
    old = OldPath(exePath)
    old.unlink(missing_ok=True)
    exePath.rename(old)
    try:
        downloaded.rename(exePath)
    except OSError:
        old.rename(exePath)
        raise


def Relaunch(exePath: Path, dataDir: Path, minimized: bool) -> None:
    """Starts the new exe, which waits for this process (and the exe's own launcher process, its parent) to end."""
    pids = f"{os.getpid()},{os.getppid()}"
    arguments = [str(exePath), "--data-dir", str(dataDir), "desktop", "--after-update", pids]
    if minimized:
        arguments.append("--minimized")
    # the new exe unpacks its own files instead of reusing this one's, which go away with this process
    environment = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.Popen(arguments, env=environment, close_fds=True,
                     creationflags=(DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP))


def WaitForExit(pids: str, timeout: float = EXIT_WAIT_SECONDS) -> None:
    """--after-update: waits for the old exe's processes to end, then removes the old exe."""
    kernel32 = ctypes.windll.kernel32
    deadline = time.monotonic() + timeout
    for text in pids.split(","):
        handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(text)) if text.isdigit() else 0
        if not handle:
            # already gone
            continue
        remaining = max(0.0, deadline - time.monotonic())
        kernel32.WaitForSingleObject(handle, int(remaining * 1000))
        kernel32.CloseHandle(handle)


def RemoveOld(exePath: Path) -> None:
    try:
        OldPath(exePath).unlink(missing_ok=True)
    except OSError as error:
        log.info("could not remove the previous exe yet: %s", error)
