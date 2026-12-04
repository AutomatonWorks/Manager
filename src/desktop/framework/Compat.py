"""Small get()/set()-style shims matching the tkinter widget APIs Ultra's GUI was written against (Ultra's
gui/framework/compat.py), so the mixin logic ported from Tk keeps its call sites."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox


class BoolVar:
    """tkinter.BooleanVar's Get()/Set() interface, optionally bound to a checkable QAction/QCheckBox so toggling the
    real widget updates the value read back via Get()."""

    def __init__(self, initial: bool = False) -> None:
        self._value = bool(initial)
        self._widget = None

    def Bind(self, widget) -> None:
        # same reasoning as Set() below: the INITIAL setChecked() must not fire toggled either. Binding a value that
        # happens to already be True must not invoke that action's handler mid-construction, before the rest of
        # __init__ has even built the widgets the handler expects to exist
        self._widget = widget
        widget.blockSignals(True)
        try:
            widget.setChecked(self._value)
        finally:
            widget.blockSignals(False)

    def Get(self) -> bool:
        return self._widget.isChecked() if (self._widget is not None) else self._value

    def Set(self, value: bool) -> None:
        # tkinter.BooleanVar.set() never re-invokes a checkbutton's own command= handler, only real user interaction
        # does. QAction/QCheckBox.toggled fires on ANY setChecked() though, so a programmatic Set() has to block it
        # or code written against the Tk semantics (several mixins clear one toggle from inside another's own
        # handler) double-fires.
        self._value = bool(value)
        if self._widget is not None:
            self._widget.blockSignals(True)
            try:
                self._widget.setChecked(self._value)
            finally:
                self._widget.blockSignals(False)


class Dropdown(QComboBox):
    """QComboBox with CTkOptionMenu's Get()/Set(value) interface."""

    def Get(self) -> str:
        return self.currentText()

    def Set(self, value: str) -> None:
        self.setCurrentText(value)
