r"""Builds the Windows client into one AutomatonManager.exe with PyInstaller (Ultra's build.py).

    uv run --with pyinstaller python scripts/BuildExe.py            # windowed, asks for admin -> .compiled\AutomatonManager.exe
    uv run --with pyinstaller python scripts/BuildExe.py --console  # keeps a console (the serve, agent and pair modes print)

The web app must be built first (pnpm build in web/ writes src/webui): the exe serves it in standalone mode.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src"
SPEC = ROOT / "packaging" / "AutomatonManager.spec"
BUILD = ROOT / "build"
PACKAGE_ROOT = BUILD / "pkgroot"
DIST = ROOT / ".compiled"
COMPANY_NAME = "AutomatonWorks"
DESCRIPTION = "Runs, schedules and watches the automatons from one dashboard, alone on a PC or as a server for several"
VERSION_INFO = """\
VSVersionInfo(
    ffi=FixedFileInfo(filevers=({commas}, 0), prodvers=({commas}, 0)),
    kids=[
        StringFileInfo([StringTable('040904B0', [
            StringStruct('CompanyName', '{company}'),
            StringStruct('FileDescription', 'Automaton Manager'),
            StringStruct('FileVersion', '{version}'),
            StringStruct('InternalName', 'AutomatonManager'),
            StringStruct('LegalCopyright', 'Copyright (C) {year} {company}'),
            StringStruct('OriginalFilename', 'AutomatonManager.exe'),
            StringStruct('ProductName', 'Automaton Manager'),
            StringStruct('ProductVersion', '{version}'),
            StringStruct('Comments', '{description}'),
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])]),
    ],
)
"""


def _WriteVersionFile() -> None:
    version = (SOURCE / "VERSION").read_text(encoding="utf-8").strip()
    text = VERSION_INFO.format(version=version, commas=version.replace(".", ", "), company=COMPANY_NAME,
                               year=date.today().year, description=DESCRIPTION)
    BUILD.mkdir(exist_ok=True)
    (BUILD / "version_info.txt").write_bytes(text.encode("utf-8"))


def _CopyPackage() -> None:
    """A plain copy of src/ as automaton_manager: PyInstaller does not follow the editable install's path mapping."""
    shutil.rmtree(PACKAGE_ROOT, ignore_errors=True)
    shutil.copytree(SOURCE, PACKAGE_ROOT / "automaton_manager",
                    ignore=shutil.ignore_patterns("__pycache__", "webui"))


def Main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--console", action="store_true")
    parser.add_argument("--no-admin", action="store_true")
    options = parser.parse_args()
    if not (SOURCE / "webui" / "index.html").is_file():
        print("src/webui is missing: build the web app first (pnpm build in web/).", file=sys.stderr)
        return 2
    _WriteVersionFile()
    _CopyPackage()
    specArguments = [flag for flag, wanted in (("--console", options.console), ("--no-admin", options.no_admin))
                     if wanted]
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(DIST),
               "--workpath", str(BUILD / "pyinstaller"), str(SPEC), "--", *specArguments]
    return subprocess.call(command, cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(Main())
