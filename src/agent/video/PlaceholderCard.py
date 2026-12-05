"""The "No game window to show" card (Ultra's capture.py placeholder), streamed whenever there is no window to crop
to: broadcasting the whole screen to whoever watches is a worse default than a blank card.

Ultra drew it with Pillow in Segoe UI; Pillow is not a dependency here and the bundled FFmpeg has no drawtext, so the
text comes from a small bitmap font holding only the letters it needs, scaled up.
"""

from __future__ import annotations

import av

WIDTH = 640
HEIGHT = 360
BACKGROUND = (20, 21, 26)
INK = (139, 143, 163)
TEXT = "No game window to show"
# each glyph dot becomes a SCALE x SCALE square; the cap height (7 rows) comes out close to Ultra's 24 px font
SCALE = 3
GLYPH_WIDTH = 5
CAP_ROWS = 7
ADVANCE = GLYPH_WIDTH + 1

# 5 x 9 dots, rows 7 and 8 are the descender
_GLYPHS = {
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1", ".....", "....."],
    "a": [".....", ".....", ".111.", "....1", ".1111", "1...1", ".1111", ".....", "....."],
    "d": ["....1", "....1", ".1111", "1...1", "1...1", "1...1", ".1111", ".....", "....."],
    "e": [".....", ".....", ".111.", "1...1", "11111", "1....", ".111.", ".....", "....."],
    "g": [".....", ".....", ".1111", "1...1", "1...1", "1...1", ".1111", "....1", ".111."],
    "h": ["1....", "1....", "1.11.", "11..1", "1...1", "1...1", "1...1", ".....", "....."],
    "i": ["..1..", ".....", ".11..", "..1..", "..1..", "..1..", ".111.", ".....", "....."],
    "m": [".....", ".....", "11.1.", "1.1.1", "1.1.1", "1.1.1", "1.1.1", ".....", "....."],
    "n": [".....", ".....", "1.11.", "11..1", "1...1", "1...1", "1...1", ".....", "....."],
    "o": [".....", ".....", ".111.", "1...1", "1...1", "1...1", ".111.", ".....", "....."],
    "s": [".....", ".....", ".1111", "1....", ".111.", "....1", "1111.", ".....", "....."],
    "t": ["..1..", "..1..", "11111", "..1..", "..1..", "..1..", "...11", ".....", "....."],
    "w": [".....", ".....", "1...1", "1...1", "1.1.1", "1.1.1", ".1.1.", ".....", "....."],
    " ": ["....."] * 9,
}

_pixels: bytes | None = None


def _Dots(text: str) -> list[tuple[int, int]]:
    """(column, row) of every lit dot of the text, in glyph units."""
    dots = []
    for index, letter in enumerate(text):
        for row, line in enumerate(_GLYPHS[letter]):
            dots.extend(((index * ADVANCE) + column, row) for column, mark in enumerate(line) if mark == "1")
    return dots


def CardPixels() -> bytes:
    """The card as packed RGB, WIDTH x HEIGHT, the text centred on its cap height."""
    pixels = bytearray(bytes(BACKGROUND) * (WIDTH * HEIGHT))
    textWidth = ((len(TEXT) * ADVANCE) - 1) * SCALE
    left = (WIDTH - textWidth) // 2
    top = (HEIGHT - (CAP_ROWS * SCALE)) // 2
    ink = bytes(INK) * SCALE
    for column, row in _Dots(TEXT):
        x = left + (column * SCALE)
        for y in range(top + (row * SCALE), top + ((row + 1) * SCALE)):
            start = ((y * WIDTH) + x) * 3
            pixels[start:start + len(ink)] = ink
    return bytes(pixels)


def CardFrame() -> av.VideoFrame:
    """The card as a new NV12 frame, what the encoders take: each stream stamps its own pts on it. The pixels are
    drawn once."""
    global _pixels
    if _pixels is None:
        _pixels = CardPixels()
    frame = av.VideoFrame(WIDTH, HEIGHT, "rgb24")
    # WIDTH x 3 bytes is already a whole aligned row: the plane takes the packed pixels as they are
    frame.planes[0].update(_pixels)
    return frame.reformat(format="nv12")
