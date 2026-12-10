"""Turns a stored icon (a body plus its box) into a standalone SVG. The bodies come from npm packages, so one that
could run script or load something is refused instead of served."""

from __future__ import annotations

import re

DEFAULT_SIZE = 16
QUARTER_TURN = 90

# an icon body is a few shapes; anything with these in it is not one
UNSAFE_BODY = re.compile(r"<\s*(script|foreignObject|iframe|object|embed)\b|\bon\w+\s*=|javascript:|<!"
                         r"|href\s*=\s*[\"']?\s*(https?:|//)", re.IGNORECASE)


def _Number(value: float) -> str:
    return f"{value:g}"


def _Transform(icon: dict, box: tuple[float, float, float, float]) -> tuple[str, tuple[float, float, float, float]]:
    """The transform that applies the icon's flips and rotation to its body, and the box the result sits in."""
    left, top, width, height = box
    centerX = left + (width / 2)
    centerY = top + (height / 2)
    parts: list[str] = []
    turns = icon.get("rotate", 0) % 4
    if turns:
        parts.append(f"rotate({turns * QUARTER_TURN} {_Number(centerX)} {_Number(centerY)})")
    if icon.get("hFlip"):
        parts.append(f"translate({_Number(2 * centerX)} 0) scale(-1 1)")
    if icon.get("vFlip"):
        parts.append(f"translate(0 {_Number(2 * centerY)}) scale(1 -1)")
    if (turns % 2) == 1:
        box = (centerX - (height / 2), centerY - (width / 2), height, width)
    return " ".join(parts), box


def RenderSvg(icon: dict, packSize: tuple[int | None, int | None]) -> str | None:
    """None when the body is not safe to serve."""
    body = icon.get("body", "")
    if UNSAFE_BODY.search(body):
        return None
    width = icon.get("width") or packSize[0] or DEFAULT_SIZE
    height = icon.get("height") or packSize[1] or DEFAULT_SIZE
    transform, (left, top, boxWidth, boxHeight) = _Transform(icon, (icon.get("left", 0), icon.get("top", 0),
                                                                     width, height))
    inner = f'<g transform="{transform}">{body}</g>' if transform else body
    viewBox = " ".join(_Number(value) for value in (left, top, boxWidth, boxHeight))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewBox}" width="1em" height="1em">{inner}</svg>'
