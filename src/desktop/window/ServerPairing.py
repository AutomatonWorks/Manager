"""Pairing this PC with a remote server by PIN: ask for the server's address, show the PIN the server handed out
until someone approves it in the dashboard (Clients), then hand back the agent's address and token. Laid out like the
HoYoLAB login dialog: a status line and Cancel, the request itself in a worker thread."""

from __future__ import annotations

import threading
from collections.abc import Callable

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDialog, QInputDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from automaton_manager.desktop.hoyolab.AccountPicker import CenterOver
from automaton_manager.desktop.hoyolab.MainThreadCall import MainThreadCall, Quietly

TITLE = "Pair with a server"
ADDRESS_DIALOG_SIZE = (380, 150)
PIN_DIALOG_SIZE = (380, 195)
PIN_POINT_SIZE = 28

# called with the PairResult (None when cancelled or failed) and the failure message ("" unless it failed)
type PairingDone = Callable[[object | None, str], None]


def DashboardAddress(serverUrl: str) -> str:
    """The address as the browser opens it; what was typed when it is not an address (pairing then says why)."""
    # imported here: the module belongs to the agent and is only needed once someone pairs
    from automaton_manager.agent import Pairing

    try:
        return Pairing.NormalizeServerUrl(serverUrl)
    except Pairing.PairingFailed:
        return serverUrl


def AskServerAddress(owner: QWidget, current: str) -> str:
    """The address typed in, or "" when the user cancelled."""
    dialog = QInputDialog(owner)
    dialog.setWindowTitle(TITLE)
    dialog.setLabelText("The server's address (as in the browser's address bar).\n"
                        "Its dashboard approves this PC with a PIN.")
    dialog.setTextValue(current)
    CenterOver(owner, dialog, ADDRESS_DIALOG_SIZE)
    accepted = dialog.exec()
    value = (dialog.textValue() if accepted else "").strip()
    dialog.deleteLater()
    return value


class PairingDialog:
    """One pairing attempt; `done` runs on the main thread."""

    def __init__(self, owner: QWidget, serverUrl: str, clientId: str, name: str, done: PairingDone) -> None:
        self.owner = owner
        self.serverUrl = serverUrl
        self.clientId = clientId
        self.name = name
        self.done = done
        self.cancel = threading.Event()
        self.mainThread = MainThreadCall(owner)
        self.dialog = QDialog(owner)
        self.dialog.setWindowTitle(TITLE)
        self.dialog.setModal(True)
        layout = QVBoxLayout(self.dialog)
        self.pinLabel = QLabel("Contacting the server...")
        layout.addWidget(self.pinLabel)
        # the server it found or was given, linked: its dashboard is where the PIN gets approved
        serverLabel = QLabel(f'Server: <a href="{DashboardAddress(serverUrl)}">{DashboardAddress(serverUrl)}</a>')
        serverLabel.setOpenExternalLinks(True)
        layout.addWidget(serverLabel)
        self.hintLabel = QLabel("")
        self.hintLabel.setObjectName("dim")
        self.hintLabel.setWordWrap(True)
        layout.addWidget(self.hintLabel)
        self.cancelButton = QPushButton("Cancel")
        self.cancelButton.setObjectName("danger")
        self.cancelButton.clicked.connect(self.cancel.set)
        layout.addWidget(self.cancelButton)
        # the X and Esc close the dialog without touching Cancel; the request would keep waiting for an approval
        self.dialog.finished.connect(lambda _result: self.cancel.set())

    def Start(self) -> None:
        CenterOver(self.owner, self.dialog, PIN_DIALOG_SIZE)
        threading.Thread(target=self._Request, daemon=True, name="pairing").start()

    def ShowPin(self, pin: str) -> None:
        font = QFont()
        font.setPointSize(PIN_POINT_SIZE)
        font.setBold(True)
        self.pinLabel.setFont(font)
        self.pinLabel.setText(f"Pairing PIN: {pin}")
        self.hintLabel.setText("Type this PIN in the dashboard (Clients) to approve this PC.")

    def _Request(self) -> None:
        # imported here: the module belongs to the agent and is only needed once someone pairs
        from automaton_manager.agent import Pairing

        def OnPin(pin: str) -> None:
            self.mainThread.Soon(lambda: Quietly(lambda: self.ShowPin(pin)))

        # the message is built here: the exception is gone once the except block ends, long before the main thread
        # runs the call
        try:
            result = Pairing.RequestPairing(self.serverUrl, self.clientId, self.name, OnPin, self.cancel)
        except Pairing.PairingFailed as error:
            message = str(error)
        except Exception as error:
            message = f"Pairing failed: {error}"
        else:
            self.mainThread.Soon(lambda: self._Finish(result, ""))
            return
        self.mainThread.Soon(lambda: self._Finish(None, message))

    def _Finish(self, result, error: str) -> None:
        Quietly(self.dialog.close)
        self.dialog.deleteLater()
        self.mainThread.deleteLater()
        self.done(result, error)
