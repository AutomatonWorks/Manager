"""A QR code painted from segno's module matrix: black on white with the standard quiet zone, whatever the theme,
since phone cameras read dark-on-light best."""

from __future__ import annotations

import segno
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QLabel

QUIET_ZONE_MODULES = 4
MODULE_PIXELS = 4
# QR colors are part of the code, not of the theme
LIGHT = "#ffffff"
DARK = "#000000"


def QrPixmap(text: str, modulePixels: int = MODULE_PIXELS) -> QPixmap:
    matrix = segno.make(text, error="m", micro=False).matrix
    modules = len(matrix) + (2 * QUIET_ZONE_MODULES)
    pixmap = QPixmap(modules * modulePixels, modules * modulePixels)
    pixmap.fill(QColor(LIGHT))
    painter = QPainter(pixmap)
    for row, line in enumerate(matrix):
        for column, dark in enumerate(line):
            if dark:
                painter.fillRect((column + QUIET_ZONE_MODULES) * modulePixels,
                                 (row + QUIET_ZONE_MODULES) * modulePixels, modulePixels, modulePixels, QColor(DARK))
    painter.end()
    return pixmap


class QrCode(QLabel):
    def __init__(self) -> None:
        super().__init__()
        self.text = ""
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def SetText(self, text: str) -> None:
        self.text = text
        if text:
            self.setPixmap(QrPixmap(text))
        else:
            self.clear()
