"""Text set at an angle, put back in the order it is read.

Engineering drawings print their dimensions and notes turned a quarter turn. A CAD plot
often writes such a note one glyph at a time, and not always in reading order, so a reader
that follows the order the file stores, or the order the characters sit in on a line, reads
"51.60" as "06.15" and "UNLESS OTHERWISE SPECIFIED" as "DEIFICEPS ESIWREHTO SSELNU". Where a
character sits on the page does not lie: along the direction the text runs, its place is its
place in the line. So those characters are read by position, along the direction their own
matrix gives them, and the rest of the page is read as it was.
"""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Any


def _direction(char: dict[str, Any]) -> tuple[float, float] | None:
    """The unit vector the text runs along in a character's matrix, in top-down page space."""
    matrix = char.get("matrix")
    if not matrix or len(matrix) < 4:
        return None
    a, b = float(matrix[0]), float(matrix[1])
    norm = math.hypot(a, b)
    if norm == 0:
        return None
    # pdfplumber's matrix is in PDF space (y up); the page coordinates it reports are y down.
    return a / norm, -b / norm


def is_turned(char: dict[str, Any]) -> bool:
    """Whether a character is set at an angle to the page's horizontal."""
    if char.get("upright", True):
        return False
    direction = _direction(char)
    if direction is None:
        return False
    return abs(direction[1]) > 0.2


def turned_chars(page: Any) -> list[dict[str, Any]]:
    try:
        return [c for c in page.chars if is_turned(c)]
    except Exception:
        return []


def _read_group(
    chars: list[dict[str, Any]], direction: tuple[float, float]
) -> tuple[list[str], int]:
    """The group's lines, and how many of them the file stores back to front."""
    dx, dy = direction
    # Perpendicular axis, so characters on one line share it.
    px, py = -dy, dx

    def centre(c: dict[str, Any]) -> tuple[float, float]:
        return (c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2

    keyed = []
    order = {id(c): n for n, c in enumerate(chars)}
    for c in chars:
        cx, cy = centre(c)
        keyed.append((cx * px + cy * py, cx * dx + cy * dy, c))
    keyed.sort(key=lambda k: k[0])

    lines: list[list[tuple[float, float, dict[str, Any]]]] = []
    for item in keyed:
        size = float(item[2].get("size") or 8.0)
        if lines and abs(item[0] - lines[-1][-1][0]) <= size * 0.5:
            lines[-1].append(item)
        else:
            lines.append([item])

    out = []
    backwards = 0
    for line in lines:
        line.sort(key=lambda k: k[1])
        if len(line) > 2:
            stored = [order[id(c)] for _, _, c in line]
            falling = sum(1 for a, b in pairwise(stored) if b < a)
            if falling > (len(stored) - 1) / 2:
                backwards += 1
        text = ""
        previous = None
        for _, along, c in line:
            glyph = str(c.get("text", ""))
            if previous is not None:
                size = float(c.get("size") or 8.0)
                prev_end = previous[1] + float(previous[2].get("size") or 8.0) * 0.5
                if along - prev_end > size * 0.6 and not glyph.isspace() and not text.endswith(" "):
                    text += " "
            text += glyph
            previous = (None, along, c)
        text = " ".join(text.split())
        if text:
            out.append(text)
    return out, backwards


def read_turned(chars: list[dict[str, Any]]) -> tuple[list[str], int]:
    """Lines of text for characters set at an angle, and how many lines are stored backwards."""
    groups: dict[int, list[dict[str, Any]]] = {}
    for c in chars:
        direction = _direction(c)
        if direction is None:
            continue
        angle = round(math.degrees(math.atan2(direction[1], direction[0])) / 90) * 90 % 360
        groups.setdefault(angle, []).append(c)
    lines: list[str] = []
    backwards = 0
    for angle in sorted(groups):
        rad = math.radians(angle)
        direction = (round(math.cos(rad)), round(math.sin(rad)))
        found, back = _read_group(groups[angle], direction)
        lines.extend(found)
        backwards += back
    return lines, backwards
