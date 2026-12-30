"""The weave: how a covered value looks in every picture complydoc writes.

Slanted ink lines on a pale strip. The strip is opaque and painted from the box's size
and place alone, so nothing of what was under it is left in the pixels.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

__all__ = ["cover_with_weave"]

INK = (26, 32, 54)
PALE_INK = (190, 193, 202)
"""For a document a model will read. OCR takes dark lines for letters and garbles the words
beside them; it passes over these, and reads the rest of the page better than beside a
solid black box."""
STRIP = (237, 237, 239)
_LINES_PER_HEIGHT = 5.2
_STROKE = 0.42
"""The share of the space from one line to the next that is ink."""
_MIN_PITCH_PX = 5.0
"""Closer than this, the lines run together into grey."""
_SMOOTHING = 4


def cover_with_weave(
    image: Image.Image, box: tuple[float, float, float, float], *, pale: bool = False
) -> None:
    """Paint over `box`, in pixels, in place. Works on grayscale and RGB images.

    `pale` is for a document a model will read, rather than a picture for a person.
    """
    from PIL import Image, ImageDraw

    x0, y0 = max(0, math.floor(box[0])), max(0, math.floor(box[1]))
    x1, y1 = min(image.width, math.ceil(box[2])), min(image.height, math.ceil(box[3]))
    width, height = x1 - x0, y1 - y0
    if width <= 0 or height <= 0:
        return

    pitch = max(_MIN_PITCH_PX, height / _LINES_PER_HEIGHT)
    # Drawn larger and brought down, since Pillow draws lines with hard edges.
    lines = Image.new("L", (width * _SMOOTHING, height * _SMOOTHING), 0)
    draw = ImageDraw.Draw(lines)
    step = pitch * math.sqrt(2) * _SMOOTHING
    stroke = step * _STROKE
    # Each line leans up to the right, so its foot starts a height to the left of its head.
    foot = -float(lines.height)
    while foot < lines.width:
        head = foot + lines.height
        draw.polygon(
            [(foot, lines.height), (foot + stroke, lines.height), (head + stroke, 0), (head, 0)],
            fill=255,
        )
        foot += step
    lines = lines.resize((width, height), Image.Resampling.BOX)

    strip = Image.new("RGB", (width, height), STRIP)
    strip.paste(PALE_INK if pale else INK, (0, 0), lines)
    image.paste(strip.convert(image.mode), (x0, y0))
