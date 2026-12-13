"""Page-local character offsets through successive edits, without retaining source text."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from operator import attrgetter
from typing import Literal

REMOVED = "[hidden text removed]"


@dataclass(frozen=True, slots=True)
class RemovedSpan:
    """A range taken out of the original page, in Python slice coordinates.

    A passage can contain invisible runs. Both are reported in their original positions.
    """

    page: int | None
    """Page number for a file, None for plain text."""
    start: int
    end: int
    kind: Literal["passage", "invisible"]


@dataclass(frozen=True, slots=True)
class _Edit:
    start: int
    end: int
    output_start: int
    output_end: int


@dataclass(frozen=True, slots=True)
class Layer:
    """One pass of ordered, non-overlapping edits in the same input coordinates."""

    page: int | None
    kind: Literal["passage", "invisible", "number"]
    edits: tuple[_Edit, ...]

    def boundary(self, position: int, *, end: bool) -> int:
        # Locate the first or last *included* character. At a deletion this puts
        # the two neighbouring slices on opposite sides of the removed run.
        index = bisect_right(self.edits, position - int(end), key=attrgetter("output_start")) - 1
        if index < 0:
            return position
        edit = self.edits[index]
        if position < edit.output_end:
            return edit.end if end else edit.start
        return edit.end + position - edit.output_end


def record(
    layers: list[Layer],
    page: int | None,
    kind: Literal["passage", "invisible", "number"],
    changes: Sequence[tuple[int, int, int]],
) -> None:
    """Record (input start, input end, replacement length) as the text is edited."""
    edits = []
    shift = 0
    for start, end, size in changes:
        edits.append(_Edit(start, end, start + shift, start + shift + size))
        shift += size - (end - start)
    if edits:
        layers.append(Layer(page, kind, tuple(edits)))


def original(layers: Sequence[Layer], start: int, end: int) -> tuple[int, int]:
    for layer in reversed(layers):
        start = layer.boundary(start, end=False)
        end = layer.boundary(end, end=True)
    return start, end


def removals(layers: Sequence[Layer]) -> tuple[RemovedSpan, ...]:
    prior: dict[int | None, list[Layer]] = {}
    spans = []
    for layer in layers:
        if layer.kind == "number":
            continue
        here = prior.setdefault(layer.page, [])
        for edit in layer.edits:
            start, end = original(here, edit.start, edit.end)
            spans.append(RemovedSpan(layer.page, start, end, layer.kind))
        here.append(layer)
    return tuple(sorted(spans, key=lambda span: (span.page or 0, span.start)))


def strip_characters(text: str, page: int | None, layers: list[Layer]) -> str:
    from complydoc.hidden.unicode import strip_invisible

    changes: list[tuple[int, int, int]] = []
    clean = strip_invisible(text, changes)
    record(layers, page, "invisible", changes)
    return clean


def replace_instructions(
    text: str, spans: Sequence[tuple[int, int]], page: int | None, layers: list[Layer]
) -> str:
    if not spans:
        return text
    record(layers, page, "passage", [(start, end, len(REMOVED)) for start, end in spans])
    pieces = []
    position = 0
    for start, end in spans:
        pieces.append(text[position:start])
        position = end
    pieces.append(text[position:])
    return REMOVED.join(pieces)
