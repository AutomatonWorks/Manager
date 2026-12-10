"""Deploys this checkout to the server: python deploy.py [--ssh HOST] (the VS Code extension's Deploy).

What goes is the working tree as it is on disk, committed or not: every tracked file plus the untracked ones git does
not ignore. The source travels as a tar over ssh, the server builds the image from it under the tag its compose file
runs, recreates the container and is waited on until /api/health answers with this checkout's automaton_manager/VERSION.

The server side is a compose stack running the image with podman, as the podman user through `sudo asp` (the README's
Docker section). Edit the constants below for another server. Needs ssh and git on PATH and a key for the host: ssh
runs with BatchMode, so a missing key fails at once instead of waiting on a password prompt.
"""

from __future__ import annotations

import argparse
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from BuildConsole import CYAN, GREEN, RED, YELLOW, BuildTimer, Colored, RunQuiet, StepProgress

# a Host from ~/.ssh/config, or user@host
DEFAULT_SSH = "podvm"
IMAGE = "ghcr.io/automatonworks/automaton-manager:latest"
STACK_DIR = "/opt/automaton-manager-docker"
HEALTH_URL = "http://localhost:8421/api/health"
REMOTE_TAR = "/tmp/automaton-manager-src.tar"
REMOTE_BUILD = "/tmp/automaton-manager-build"
HEALTH_WAIT_SECONDS = 90
UPLOAD_STEP = "Sending the source"
UNPACK_STEP = "Unpacking it on the server"
IMAGE_STEP = "Building the image"
RESTART_STEP = "Restarting the container"
PRUNE_STEP = "Pruning old images"
HEALTH_STEP = "Waiting for the new version"
DEPLOY_STEPS = [UPLOAD_STEP, UNPACK_STEP, IMAGE_STEP, RESTART_STEP, PRUNE_STEP, HEALTH_STEP]


def _Tool(name: str) -> str:
    executable = shutil.which(name)
    if executable is None:
        raise SystemExit(f"{name} not found on PATH")
    return executable


def _Git(*args: str) -> str:
    return subprocess.run([_Tool("git"), *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def _SshCommand(host: str, remote: str) -> list[str]:
    return [_Tool("ssh"), "-o", "BatchMode=yes", host, remote]


def _Ssh(host: str, remote: str, step: str) -> None:
    exitCode = RunQuiet(_SshCommand(host, remote))
    if exitCode != 0:
        raise SystemExit(f"{step} failed on {host} with exit code {exitCode}")


def _AsPodman(command: str) -> str:
    return f"sudo asp {shlex.quote(command)}"


def _WorkingTreeFiles() -> list[str]:
    listed = _Git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
    # a tracked file deleted on disk is still listed by --cached
    return [path for path in listed if path and (ROOT / path).is_file()]


def _WriteWorkingTreeTar(destination: Path) -> None:
    with tarfile.open(destination, "w") as archive:
        for path in _WorkingTreeFiles():
            archive.add(ROOT / path, arcname=path)


def _Upload(host: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "source.tar"
        _WriteWorkingTreeTar(source)
        with source.open("rb") as tar:
            uploadExit = RunQuiet(_SshCommand(host, f"cat > {REMOTE_TAR}"), stdin=tar)
    if uploadExit != 0:
        raise SystemExit(f"sending the source to {host} failed")


def _BuildAndRestart(host: str, progress: StepProgress) -> None:
    progress.Next(UNPACK_STEP)
    unpack = (f"rm -rf {REMOTE_BUILD} && mkdir -p {REMOTE_BUILD} && tar -xf {REMOTE_TAR} -C {REMOTE_BUILD} "
              f"&& rm -f {REMOTE_TAR} && chmod -R a+rX {REMOTE_BUILD}")
    _Ssh(host, unpack, "unpacking the source")
    progress.Next(IMAGE_STEP)
    try:
        _Ssh(host, _AsPodman(f"cd {REMOTE_BUILD} && podman build -t {IMAGE} ."), "building the image")
    finally:
        _Ssh(host, f"rm -rf {REMOTE_BUILD}", "removing the build folder")
    progress.Next(RESTART_STEP)
    # the tag stays the same, so compose would keep the running container without the recreate
    _Ssh(host, _AsPodman(f"cd {STACK_DIR} && podman compose up -d --force-recreate"), "restarting the container")
    progress.Next(PRUNE_STEP)
    _Ssh(host, _AsPodman("podman image prune -f"), "pruning old images")


def _WaitForVersion(host: str, version: str) -> None:
    deadline = time.monotonic() + HEALTH_WAIT_SECONDS
    answer = ""
    while time.monotonic() < deadline:
        result = subprocess.run(_SshCommand(host, f"curl -sf -m 5 {HEALTH_URL}"), capture_output=True, text=True,
                                check=False)
        answer = result.stdout.strip()
        if f'"version":"{version}"' in answer.replace(" ", ""):
            return
        time.sleep(3)
    raise SystemExit(f"the server did not come back as {version} within {HEALTH_WAIT_SECONDS} s (last answer: "
                     f"{answer or 'none'})")


def _Deploy(host: str, version: str, progress: StepProgress) -> None:
    progress.Next(UPLOAD_STEP)
    _Upload(host)
    _BuildAndRestart(host, progress)
    progress.Next(HEALTH_STEP)
    _WaitForVersion(host, version)


def Main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ssh", default=DEFAULT_SSH, help=f"ssh destination (default {DEFAULT_SSH})")
    host = parser.parse_args().ssh
    version = (ROOT / "automaton_manager" / "VERSION").read_text(encoding="utf-8").strip()
    commit = _Git("log", "-1", "--format=%h %s")
    timer = BuildTimer()
    print(Colored(f"Deploying {version} (on top of {commit}) to {host}...", CYAN), flush=True)
    if _Git("status", "--porcelain"):
        print(Colored("Uncommitted changes included.", YELLOW), flush=True)
    try:
        _Deploy(host, version, StepProgress(DEPLOY_STEPS, timer))
    except SystemExit as failure:
        print(Colored(f"Deploy FAILED after {timer.Elapsed()}: {failure.code}", RED), file=sys.stderr)
        return 1
    print(Colored(f"Deployed {version} in {timer.Elapsed()}", GREEN))
    return 0


if __name__ == "__main__":
    raise SystemExit(Main())
