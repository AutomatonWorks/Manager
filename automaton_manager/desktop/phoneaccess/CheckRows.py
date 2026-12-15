"""The check-list rows of the wizard (the own-address checks and the setup steps): a state icon (faint circle, a
turning arc, a green tick or a red cross), the row's text, and a line under it for a note or what went wrong."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from automaton_manager.desktop.framework.Theme import Repolish

PENDING = "pending"
RUNNING = "running"
DONE = "done"
FAILED = "failed"

ICON_SIDE = 16
PEN_WIDTH = 2.0
SPIN_MS = 60
SPIN_STEP_DEGREES = 30
ARC_SPAN_DEGREES = 90
# QPainter angles are in 1/16 degree
QT_DEGREE = 16


class StateIcon(QWidget):
    def __init__(self, tokens: dict) -> None:
        super().__init__()
        self.tokens = tokens
        self.state = PENDING
        self.angle = 0
        self.setFixedSize(ICON_SIDE, ICON_SIDE)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._Spin)

    def SetState(self, state: str) -> None:
        self.state = state
        if state == RUNNING:
            self._timer.start(SPIN_MS)
        else:
            self._timer.stop()
        self.update()

    def _Spin(self) -> None:
        self.angle = (self.angle + SPIN_STEP_DEGREES) % 360
        self.update()

    def _Pen(self, token: str) -> QPen:
        pen = QPen(QColor(self.tokens[token]))
        pen.setWidthF(PEN_WIDTH)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        return pen

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = float(ICON_SIDE)
        if self.state == DONE:
            painter.setPen(self._Pen("ok"))
            painter.drawPolyline([QPointF(side * 0.19, side * 0.53), QPointF(side * 0.38, side * 0.72),
                                  QPointF(side * 0.81, side * 0.28)])
        elif self.state == FAILED:
            painter.setPen(self._Pen("danger"))
            painter.drawLine(QPointF(side * 0.25, side * 0.25), QPointF(side * 0.75, side * 0.75))
            painter.drawLine(QPointF(side * 0.75, side * 0.25), QPointF(side * 0.25, side * 0.75))
        else:
            ring = QRectF(side * 0.16, side * 0.16, side * 0.68, side * 0.68)
            painter.setPen(self._Pen("line2"))
            painter.drawEllipse(ring)
            if self.state == RUNNING:
                painter.setPen(self._Pen("accent"))
                painter.drawArc(ring, -self.angle * QT_DEGREE, ARC_SPAN_DEGREES * QT_DEGREE)
        painter.end()


class CheckRow(QWidget):
    def __init__(self, text: str, tokens: dict) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        self.icon = StateIcon(tokens)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.title = QLabel(text)
        self.title.setWordWrap(True)
        texts.addWidget(self.title)
        self.sub = QLabel("")
        self.sub.setWordWrap(True)
        self.sub.hide()
        texts.addWidget(self.sub)
        layout.addLayout(texts, 1)
        self.Set(PENDING)

    @property
    def state(self) -> str:
        return self.icon.state

    def SetText(self, text: str) -> None:
        self.title.setText(text)

    def Set(self, state: str, sub: str = "") -> None:
        """`sub` shows under the text: in red on a failure, faint otherwise (a note, or a wait hint)."""
        self.icon.SetState(state)
        self.title.setObjectName("faint" if (state == PENDING) else "")
        self.sub.setObjectName("danger" if (state == FAILED) else "faint")
        self.sub.setText(sub)
        self.sub.setVisible(sub != "")
        Repolish(self.title)
        Repolish(self.sub)


class CheckList(QWidget):
    def __init__(self, texts: list[str], tokens: dict) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 8)
        layout.setSpacing(2)
        self.rows = [CheckRow(text, tokens) for text in texts]
        for row in self.rows:
            layout.addWidget(row)

    def Reset(self) -> None:
        for row in self.rows:
            row.Set(PENDING)

    def AllDone(self) -> bool:
        return all(row.state == DONE for row in self.rows)

    def AnyFailed(self) -> bool:
        return any(row.state == FAILED for row in self.rows)
