"""Text set at an angle: the dimensions and notes of a drawing."""

from __future__ import annotations

from complydoc.ingest.base import Document, DocumentFormat
from complydoc.readiness.base import Measurement
from complydoc.readiness.registry import signal


@signal
class TurnedTextSignal:
    id = "turned_text_share"
    name = "Text set at an angle"
    unit = "% of characters"
    why = "A file may store text set at an angle back to front, and a reader reverses it."
    applies_to = frozenset({DocumentFormat.PDF})

    def measure(self, document: Document) -> Measurement:
        pages = [p for p in document.pages if p.text.strip()]
        if not pages:
            return Measurement.na("no page had a text layer to look at")
        turned = sum(p.turned_chars for p in pages)
        total = sum(max(len(p.raw_chars), len(p.text)) for p in pages)
        backwards = sum(p.turned_backwards_lines for p in pages)
        share = round(turned / total * 100, 2) if total else 0.0
        if not turned:
            display = "none"
        else:
            display = f"{share:.1f}% ({turned} characters)"
            if backwards:
                display += f", {backwards} lines stored back to front"
        return Measurement(
            value=share,
            display=display,
            detail={
                "turned_characters": turned,
                "lines_stored_back_to_front": backwards,
                "pages_with_turned_text": sum(1 for p in pages if p.turned_chars),
            },
        )
