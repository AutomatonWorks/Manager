"""Deploys this checkout's commits to the server: python deploy.py [--ssh HOST] (the VS Code extension's Deploy).

What goes is HEAD, every local commit whether pushed or not; uncommitted changes stay behind. The source travels as
`git archive HEAD` over ssh, the server builds the image from it under the tag its compose file runs, recreates the
container and is waited on until /api/health answers with this checkout's src/VERSION.

The server side is a compose stack running the image with podman, as the podman user through `sudo asp` (the README's
Docker section). Edit the constants below for another server. Needs ssh and git on PATH and a key for the host: ssh
runs with BatchMode, so a missing key fails at once instead of waiting on a password prompt.
"""

from __future__ import annotations

import argparse
import shlex
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# a Host from ~/.ssh/config, or user@host
DEFAULT_SSH = "podvm"
IMAGE = "ghcr.io/automatonworks/automaton-manager:latest"
STACK_DIR = "/opt/automaton-manager-docker"
HEALTH_URL = "http://localhost:8421/api/health"
REMOTE_TAR = "/tmp/automaton-manager-src.tar"
REMOTE_BUILD = "/tmp/automaton-manager-build"
HEALTH_WAIT_SECONDS = 90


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
    result = subprocess.run(_SshCommand(host, remote), check=False)
    if result.returncode != 0:
        raise SystemExit(f"{step} failed on {host} with exit code {result.returncode}")


def _AsPodman(command: str) -> str:
    return f"sudo asp {shlex.quote(command)}"


def _Upload(host: str) -> None:
    archive = subprocess.Popen([_Tool("git"), "archive", "--format=tar", "HEAD"], cwd=ROOT, stdout=subprocess.PIPE)
    upload = subprocess.run(_SshCommand(host, f"cat > {REMOTE_TAR}"), stdin=archive.stdout, check=False)
    archive.stdout.close()
    if (archive.wait() != 0) or (upload.returncode != 0):
        raise SystemExit(f"sending the source to {host} failed")


def _BuildAndRestart(host: str) -> None:
    unpack = (f"rm -rf {REMOTE_BUILD} && mkdir -p {REMOTE_BUILD} && tar -xf {REMOTE_TAR} -C {REMOTE_BUILD} "
              f"&& rm -f {REMOTE_TAR} && chmod -R a+rX {REMOTE_BUILD}")
    _Ssh(host, unpack, "unpacking the source")
    try:
        _Ssh(host, _AsPodman(f"cd {REMOTE_BUILD} && podman build -t {IMAGE} ."), "building the image")
    finally:
        _Ssh(host, f"rm -rf {REMOTE_BUILD}", "removing the build folder")
    # the tag stays the same, so compose would keep the running container without the recreate
    _Ssh(host, _AsPodman(f"cd {STACK_DIR} && podman compose up -d --force-recreate"), "restarting the container")
    _Ssh(host, _AsPodman("podman image prune -f"), "pruning old images")


def _WaitForVersion(host: str, version: str) -> None:
    deadline = time.monotonic() + HEALTH_WAIT_SECONDS
    answer = ""
    while time.monotonic() < deadline:
        result = subprocess.run(_SshCommand(host, f"curl -sf -m 5 {HEALTH_URL}"), capture_output=True, text=True,
                                check=False)
        answer = result.stdout.strip()
        if f'"version":"{version}"' in answer.replace(" ", ""):
            print(f"{HEALTH_URL} answers {answer}")
            return
        time.sleep(3)
    raise SystemExit(f"the server did not come back as {version} within {HEALTH_WAIT_SECONDS} s (last answer: "
                     f"{answer or 'none'})")


def Main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ssh", default=DEFAULT_SSH, help=f"ssh destination (default {DEFAULT_SSH})")
    host = parser.parse_args().ssh
    version = _Git("show", "HEAD:src/VERSION")
    commit = _Git("log", "-1", "--format=%h %s")
    print(f"deploying {version} ({commit}) to {host}")
    if _Git("status", "--porcelain", "--untracked-files=no"):
        print("uncommitted changes are not deployed: only commits go")
    _Upload(host)
    _BuildAndRestart(host)
    _WaitForVersion(host, version)
    print(f"deployed {version}")


if __name__ == "__main__":
    Main()
