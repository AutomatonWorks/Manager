"""Small icons drawn at runtime and wrapped as QIcon (Ultra's windows/icons.py).

Drawn (not glyphs) so there are no font or unicode dependencies and no asset files to ship; supersampled 4x then
downscaled for smooth, anti-aliased edges. Ultra drew them with Pillow; this package has no Pillow, so QPainter draws
the same shapes."""

from __future__ import annotations

import tempfile
from functools import cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

ICON_CACHE_DIR = Path(tempfile.gettempdir()) / "automaton_manager_icons"
SUPERSAMPLE = 4
# trash sits on the always-colored danger button, so it alone keeps a fixed stroke regardless of theme
FIXED_STROKE = "#ecf0f5"


def _Canvas(size: int) -> tuple[QPixmap, QPainter, int]:
    side = size * SUPERSAMPLE
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    return pixmap, painter, side


def _Pen(color: str, width: float) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _Finish(pixmap: QPixmap, painter: QPainter, size: int) -> QPixmap:
    painter.end()
    return pixmap.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)


def _Polyline(painter: QPainter, side: int, points: list[tuple[float, float]]) -> None:
    painter.drawPolyline([QPointF(side * x, side * y) for x, y in points])


def _Chevron(size: int, up: bool, color: str) -> QPixmap:
    pixmap, painter, side = _Canvas(size)
    painter.setPen(_Pen(color, max(2, round(side / 7))))
    apexY, baseY = (0.37, 0.63) if up else (0.63, 0.37)
    _Polyline(painter, side, [(0.25, baseY), (0.5, apexY), (0.75, baseY)])
    return _Finish(pixmap, painter, size)


def _Trash(size: int) -> QPixmap:
    pixmap, painter, side = _Canvas(size)
    width = max(2, round(side / 12))
    painter.setPen(_Pen(FIXED_STROKE, width))
    _Polyline(painter, side, [(0.20, 0.30), (0.80, 0.30)])
    _Polyline(painter, side, [(0.40, 0.30), (0.40, 0.20), (0.60, 0.20), (0.60, 0.30)])
    _Polyline(painter, side, [(0.28, 0.33), (0.33, 0.82), (0.67, 0.82), (0.72, 0.33)])
    painter.setPen(_Pen(FIXED_STROKE, max(1, width - 2)))
    for x in (0.43, 0.57):
        _Polyline(painter, side, [(x, 0.42), (x, 0.73)])
    return _Finish(pixmap, painter, size)


def _Document(size: int, color: str) -> QPixmap:
    pixmap, painter, side = _Canvas(size)
    width = max(2, round(side / 12))
    fold = 0.22
    painter.setPen(_Pen(color, width))
    _Polyline(painter, side, [(0.28, 0.88), (0.28, 0.12), (0.72 - fold, 0.12), (0.72, 0.12 + fold), (0.72, 0.88),
                              (0.28, 0.88)])
    _Polyline(painter, side, [(0.72 - fold, 0.12), (0.72 - fold, 0.12 + fold), (0.72, 0.12 + fold)])
    painter.setPen(_Pen(color, max(1, width - 2)))
    for y in (0.42, 0.57, 0.72):
        _Polyline(painter, side, [(0.38, y), (0.62, y)])
    return _Finish(pixmap, painter, size)


def _Sun(size: int, color: str) -> QPixmap:
    # the theme toggle sits on a plain toolbar background (not a colored button like up/down/trash/document), so
    # its stroke follows the current theme's text color rather than the fixed near-white
    pixmap, painter, side = _Canvas(size)
    painter.setPen(_Pen(color, max(2, round(side / 9))))
    radius = side * 0.19
    center = side * 0.5
    painter.drawEllipse(QPointF(center, center), radius, radius)
    ray = side * 0.14
    inset = radius + (side * 0.09)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (0.71, -0.71), (0.71, 0.71), (-0.71, -0.71), (-0.71, 0.71)):
        painter.drawLine(QPointF(center + (dx * inset), center + (dy * inset)),
                         QPointF(center + (dx * (inset + ray)), center + (dy * (inset + ray))))
    return _Finish(pixmap, painter, size)


def _Moon(size: int, color: str) -> QPixmap:
    pixmap, painter, side = _Canvas(size)
    radius = side * 0.32
    center = side * 0.5
    offset = side * 0.20
    # a filled circle with a second, offset circle taken out of it leaves a crescent
    disc = QPainterPath()
    disc.addEllipse(QRectF(center - radius, center - radius, 2 * radius, 2 * radius))
    bite = QPainterPath()
    bite.addEllipse(QRectF(center - radius + offset, center - radius - (offset * 0.4), 2 * radius, 2 * radius))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(color)))
    painter.drawPath(disc.subtracted(bite))
    return _Finish(pixmap, painter, size)


def _FolderSearch(size: int, color: str) -> QPixmap:
    pixmap, painter, side = _Canvas(size)
    width = max(2, round(side / 16))
    painter.setPen(_Pen(color, width))
    # the folder's outline stops short where the magnifying glass covers its lower right corner
    _Polyline(painter, side, [(0.52, 0.80), (0.08, 0.80), (0.08, 0.20), (0.36, 0.20), (0.44, 0.29), (0.90, 0.29),
                              (0.90, 0.48)])
    _Polyline(painter, side, [(0.08, 0.38), (0.90, 0.38)])
    painter.setPen(_Pen(color, width * 1.4))
    radius = side * 0.15
    painter.drawEllipse(QPointF(side * 0.70, side * 0.67), radius, radius)
    _Polyline(painter, side, [(0.81, 0.78), (0.93, 0.90)])
    return _Finish(pixmap, painter, size)


@cache
def Trash(size: int = 16) -> QIcon:
    # always the fixed near-white stroke: only ever used on the danger (red) delete button
    return QIcon(_Trash(size))


@cache
def Document(size: int = 16, color: str = FIXED_STROKE) -> QIcon:
    return QIcon(_Document(size, color))


@cache
def Sun(size: int = 18, color: str = "#f3f5fb") -> QIcon:
    return QIcon(_Sun(size, color))


@cache
def Moon(size: int = 18, color: str = "#f3f5fb") -> QIcon:
    return QIcon(_Moon(size, color))


@cache
def FolderSearch(size: int = 64, color: str = "#f3f5fb") -> QIcon:
    return QIcon(_FolderSearch(size, color))


@cache
def ChevronDownFile(color: str = FIXED_STROKE, size: int = 16) -> str:
    """QComboBox::down-arrow needs a file path, not a QIcon: Qt draws no dropdown affordance at all once a stylesheet
    touches QComboBox::drop-down without one, so the arrow is rendered once per color and cached to disk."""
    ICON_CACHE_DIR.mkdir(exist_ok=True)
    path = ICON_CACHE_DIR / f"chevron_down_{color.lstrip('#')}_{size}.png"
    if not path.exists():
        _Chevron(size, False, color).save(str(path))
    return path.as_posix()
