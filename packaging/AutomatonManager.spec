# -*- mode: python ; coding: utf-8 -*-
"""Build recipe for AutomatonManager.exe (Ultra's AutomatonManager.spec). Run it through scripts/BuildExe.py, which
writes the version resource and passes --console / --no-admin after "--"."""

import argparse
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

parser = argparse.ArgumentParser()
parser.add_argument("--console", action="store_true")
parser.add_argument("--no-admin", action="store_true")
opts = parser.parse_args()

PACKAGING = Path(SPECPATH)
ROOT = PACKAGING.parent
SOURCE = ROOT / "automaton_manager"
NAME = "AutomatonManager"

# Qt modules the app never imports. Only a safety net: a module is bundled when imported, and none of these are.
QT_EXCLUDES = [f"PySide6.{m}" for m in (
    "QtWebEngineCore", "QtWebEngineWidgets", "QtWebEngineQuick", "QtQml", "QtQuick", "QtQuick3D",
    "QtMultimedia", "QtMultimediaWidgets", "QtCharts", "QtDataVisualization", "QtGraphs",
    "Qt3DCore", "Qt3DRender", "Qt3DExtras", "QtBluetooth", "QtNfc", "QtSensors", "QtPositioning",
    "QtLocation", "QtSerialPort", "QtSql", "QtRemoteObjects", "QtAxContainer", "QtDesigner",
    "QtPdf", "QtPdfWidgets", "QtOpenGL", "QtNetwork")]

# Binaries dropped after analysis. Excluding a module doesn't stop these: Qt plugins bring their own DLLs (the
# virtual keyboard input context pulls Quick, Qml and Network; the PDF image format pulls Qt6Pdf), and opengl32sw is
# a software OpenGL a Widgets app never loads.
DROPPED_BINARIES = {
    "opengl32sw", "qt6pdf", "qt6virtualkeyboard", "qt6quick", "qt6qml", "qt6qmlmodels",
    "qt6qmlmeta", "qt6qmlworkerscript", "qt6opengl", "qt6network",
    "qtvirtualkeyboardplugin", "qpdf", "qdirect2d", "qtuiotouchplugin",
    "qtiff", "qtga", "qwbmp", "qicns",
}

datas = [
    # read through __file__ (automaton_manager/__init__.py and server/App.py), so they sit at the package path
    (str(SOURCE / "VERSION"), "automaton_manager"),
    (str(SOURCE / "webui"), "automaton_manager/webui"),
    (str(SOURCE / "desktop" / "automaton_manager.ico"), "automaton_manager/desktop"),
    # the game tiles of + Add automaton (desktop/window/GamePicker.py)
    (str(SOURCE / "desktop" / "assets"), "automaton_manager/desktop/assets"),
    # the stage modals' images (games/StageImages.py)
    (str(SOURCE / "games" / "zzz" / "images"), "automaton_manager/games/zzz/images"),
    (str(SOURCE / "games" / "hsr" / "images"), "automaton_manager/games/hsr/images"),
]
binaries = []
hiddenimports = []
# uvicorn picks its protocol implementations by name at runtime; the video modules import aiortc and av only when a
# stream starts, and av keeps its FFmpeg DLLs beside the package
for package in ("uvicorn", "websockets", "aiortc", "av"):
    packageDatas, packageBinaries, packageHidden = collect_all(package)
    datas += packageDatas
    binaries += packageBinaries
    hiddenimports += packageHidden

a = Analysis(
    [str(PACKAGING / "Launch.py")],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    # stale contrib hooks are overridden here (pycparser, zoneinfo)
    hookspath=[str(PACKAGING / "hooks")],
    excludes=QT_EXCLUDES + ["setuptools", "pydoc_data", "numpy"],
)
a.binaries = [entry for entry in a.binaries
              if Path(entry[0]).name.lower().split(".")[0] not in DROPPED_BINARIES]

pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name=NAME,
    console=opts.console,
    # no UPX: it compressed DLLs the frozen client then crashed on at start (a segfault, no error shown)
    upx=False,
    uac_admin=not opts.no_admin,
    version=str(ROOT / "build" / "version_info.txt"),
    icon=[str(SOURCE / "desktop" / "automaton_manager.ico")],
)
