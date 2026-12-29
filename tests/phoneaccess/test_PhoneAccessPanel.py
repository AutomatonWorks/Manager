"""Phone access in the desktop window: Available / Not available in the server panel, the toolbar's Set phone
access, and a remote server's state from its health route."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from PhoneWizardRig import OpenRig, PairAndConnect, WaitFor

from automaton_manager.desktop.phoneaccess import Strings

FAKE_URL = "https://myname.duckdns.org/"


@pytest.fixture
def rig(tmp_path: Path, monkeypatch) -> Iterator[SimpleNamespace]:
    yield from OpenRig(tmp_path, monkeypatch)


def _Refresh(rig, url: str) -> None:
    rig.window._RefreshPhonePanel(force=True)
    WaitFor(lambda: rig.window.phoneAccessState.get("url", "") == url)


def test_OffSaysNotAvailableAndTheToolbarOffersIt(rig) -> None:
    from PySide6.QtGui import QAction

    rig.backend.Start()
    _Refresh(rig, "")
    assert "Phone access wizard" in [action.text() for action in rig.window.findChildren(QAction)]
    assert rig.window.phoneAvailable.text() == Strings.NOT_AVAILABLE
    assert not rig.window.phoneButton.isHidden()
    assert rig.window.phoneButton.text() == "Set phone access"


def test_SetUpSaysAvailableAndAClickOpensTheSummary(rig) -> None:
    rig.service.status.update(mode="ddns", url=FAKE_URL, provider="duckdns", certExpires="2027-03-14")
    rig.backend.Start()
    _Refresh(rig, FAKE_URL)
    window = rig.window
    assert window.phoneAvailable.text() == Strings.AVAILABLE
    assert window.phoneButton.isHidden()
    # the local server's line shows the phone access address instead of localhost
    assert rig.backend.phoneAccessUrl == FAKE_URL
    window._OpenPhoneAccess()
    assert window._phoneWizard.current == "summary"


def test_ARemoteServersStateComesFromItsHealth(rig) -> None:
    PairAndConnect(rig.window)
    rig.health["phoneAccess"] = {"mode": "ddns", "provider": "duckdns", "url": FAKE_URL, "certExpires": "2027-03-14",
                                 "renewError": False}
    _Refresh(rig, FAKE_URL)
    assert rig.backend.phoneAccessUrl == FAKE_URL
    assert rig.window.phoneAccessState["mode"] == "ddns"
    assert rig.window.phoneAvailable.text() == Strings.AVAILABLE
    rig.health["phoneAccess"] = {"mode": "off", "provider": "", "url": "", "certExpires": "", "renewError": False}
    _Refresh(rig, "")
    assert rig.backend.phoneAccessUrl == ""
    assert rig.window.phoneAvailable.text() == Strings.NOT_AVAILABLE
