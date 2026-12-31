"""Runs the e2e tests on Linux, as CI does, in this PC's WSL: `uv run python scripts/LinuxE2e.py [Playwright arguments]`.

It tests the files as they are now, uncommitted ones too, with the web app last built on Windows.
"""

from __future__ import annotations

import io
import subprocess
import sys
import tarfile

from WebBuild import ROOT, WEBUI

# relative to the WSL user's home; LinuxE2e.sh keeps its tools beside it
SOURCE = "manager-ci/source"
SCRIPT = "scripts/LinuxE2e.sh"
# kept between runs, so the installs are quick
INSTALLED = (".venv", "node_modules")


def _Wsl(*command: str, stdin: bytes | None = None, quiet: bool = False) -> int:
    output = subprocess.DEVNULL if quiet else None
    try:
        return subprocess.run(["wsl.exe", "--cd", "~", "-e", *command], input=stdin, stdout=output, stderr=output,
                              check=False).returncode
    except FileNotFoundError:
        return 1


def HasLinux() -> bool:
    return (sys.platform == "win32") and (_Wsl("bash", "-c", "command -v curl tar xz", quiet=True) == 0)


def _Checkout() -> bytes:
    """A tar of every file git would track, and the built web app."""
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                            stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
    files = {ROOT / name for name in listed.split("\0") if name}
    files.update(WEBUI.rglob("*"))
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        for path in sorted(files):
            if path.is_file():
                tar.add(path, path.relative_to(ROOT).as_posix())
    return archive.getvalue()


def _Send() -> bool:
    keep = [argument for name in INSTALLED for argument in ("!", "-name", name)]
    return ((_Wsl("mkdir", "-p", f"{SOURCE}/web") == 0)
            and (_Wsl("find", SOURCE, "-mindepth", "1", "-maxdepth", "1", *keep, "!", "-name", "web",
                      "-exec", "rm", "-rf", "{}", "+") == 0)
            and (_Wsl("find", f"{SOURCE}/web", "-mindepth", "1", "-maxdepth", "1", *keep,
                      "-exec", "rm", "-rf", "{}", "+") == 0)
            and (_Wsl("tar", "-xf", "-", "-C", SOURCE, stdin=_Checkout()) == 0))


def Main() -> int:
    if not HasLinux():
        print("This needs WSL with a Linux distribution that has curl, tar and xz")
        return 1
    if not _Send():
        return 1
    return _Wsl("bash", f"{SOURCE}/{SCRIPT}", *sys.argv[1:])


if __name__ == "__main__":
    sys.exit(Main())
