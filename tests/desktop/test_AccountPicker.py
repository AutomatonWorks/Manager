"""The game picker after a HoYoLAB login (Qt offscreen): no game can be added until the account has a name, and the
name is saved with it."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from FakeHoyolab import ACCOUNT, GENSHIN_UID

from automaton_manager.agent.accounts.HoyolabAccounts import HoyolabAccounts

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the picker is the Windows client's")


def _Clear(data: bytes) -> bytes:
    return data


@pytest.fixture
def window():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    app = widgets.QApplication.instance() or widgets.QApplication([])
    shown = widgets.QWidget()
    shown.resize(900, 600)
    yield shown
    shown.deleteLater()
    app.processEvents()


def test_AGameCanOnlyBeAddedOnceTheAccountHasAName(window, tmp_path: Path) -> None:
    from PySide6.QtWidgets import QDialog, QPushButton

    from automaton_manager.desktop.hoyolab.AccountPicker import AccountPicker

    store = HoyolabAccounts(tmp_path, protect=_Clear, unprotect=_Clear)
    picker = AccountPicker(window, store)
    preview = {"genshin": {"label": "Genshin Impact", "header": "", "lines": [], "error": None, "uid": GENSHIN_UID,
                           "nickname": "ItsNirvash"}}
    picker.Open(ACCOUNT, preview)
    dialog = next(child for child in window.findChildren(QDialog) if child.isVisible())
    add = next(button for button in dialog.findChildren(QPushButton) if button.text() == "+ Add Genshin Impact")

    assert not add.isEnabled()
    assert picker.nameField.placeholderText() == "e.g. ItsNirvash"
    picker.nameField.setText("Main")
    assert add.isEnabled()
    add.click()

    [saved] = store.Load()
    assert (saved["name"], saved["enabled"]) == ("Main", ["genshin"])
    dialog.close()

    # every game is already added, so nothing in the picker would save the new token
    picker.Open({**ACCOUNT, "ltoken_v2": "invented-fresh"}, preview)
    assert store.Load()[0]["ltoken_v2"] == "invented-fresh"
