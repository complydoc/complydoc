"""Which extraction path each page needs: its text layer, OCR, or a vision model.

    plan = plan_routes(document, config.readiness.routing)
    plan.counts  # {"text": 8, "ocr": 0, "vision": 3}

Sending every page to a vision model reads anything and costs the most; reading
the text layer costs nothing and returns nothing for a scan. Most folders are a
mix, and the mix is decided page by page.

With a vision model available:

| Route | When |
| --- | --- |
| `text` | A usable text layer, and nothing on the page that plain text loses |
| `vision` | No usable text layer, or plain text would lose the page |

A page with a text layer takes the vision route when the layer is not text (a font
with no usable mapping to characters, or an embedded OCR layer that read noise),
when it carries a table with merged or stacked header cells, or when it is mostly
picture with a caption for a text layer. A page with no text layer always does:
on two public benchmarks OCR kept far less of such pages than a vision model.

Without one (`vision: false`), routing uses only what costs nothing:

| Route | When |
| --- | --- |
| `text` | A text layer, whatever its state: it kept more than OCR even when poor |
| `ocr` | No usable text layer |

Each page carries the reason for its route, so a plan can be argued with. The
thresholds are the ones in `readiness.yaml`, under `routing`.

Given the readers a job can call (`readers`), each page of a PDF also gets the reader to send it
to. The rules above still decide when the text layer is out of the question; among the rest, a
model trained on ParseBench 2 (`complydoc.extraction.page_model`) predicts each reader's score on
the page, and the page goes to the one whose score, less `points_per_cent` for every cent it
costs a page, is highest. A page left with the text layer keeps the `text` route; any other
reader is a `vision` route.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from complydoc.config.schema import RoutingConfig
from complydoc.ingest.base import Document, DocumentFormat, Page
from complydoc.report.routing import ROUTES
from complydoc.utils.geometry import coverage_fraction

__all__ = ["ROUTES", "DocumentRouting", "PageRoute", "plan_routes"]

_log = logging.getLogger(__name__)
_EDGE_PUNCTUATION = ".,;:!?()[]\"'"
_NUMBER = re.compile(r"[\d][\d.,:/%\-]*")


@dataclass(frozen=True, slots=True)
class PageRoute:
    number: int
    route: str
    """One of `ROUTES`."""
    reason: str
    """Why this page takes this route."""
    characters: int
    """Characters of text on the page, for apportioning the text-path cost."""
    reader: str | None = None
    """The reader chosen for the page, when routing was given readers to choose between."""


@dataclass(frozen=True, slots=True)
class DocumentRouting:
    pages: list[PageRoute] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return {route: sum(1 for p in self.pages if p.route == route) for route in ROUTES}

    @property
    def route(self) -> str | None:
        """The most expensive route any page needs, which the document as a whole needs."""
        for route in reversed(ROUTES):
            if any(page.route == route for page in self.pages):
                return route
        return None


def _image_share(page: Page) -> float:
    if page.area_pt <= 0:
        return 0.0
    return coverage_fraction([b.bbox for b in page.image_blocks], page.width_pt, page.height_pt)


def _text_share(page: Page) -> float:
    if page.area_pt <= 0 or not page.text_blocks:
        return 0.0
    return coverage_fraction([b.bbox for b in page.text_blocks], page.width_pt, page.height_pt)


def _table_needs_vision(page: Page, wanted: str) -> str | None:
    """Why this page's tables need a vision model under the `wanted` setting, or None.

    Only ruled tables count. A table found from how text is aligned is a guess, and on
    pages set in columns it is often not a table at all.
    """
    ruled = [table for table in page.tables if table.detected_by == "lines"]
    if wanted == "none" or not ruled:
        return None
    if wanted == "all":
        return "a ruled table, whose structure plain text cannot carry"
    if wanted == "complex":
        if any(table.merged_cells > 0 or table.header_depth > 1 for table in ruled):
            return "a table with merged or stacked header cells, which plain text loses"
        return None
    compared = sum(table.rows_compared or 0 for table in ruled)
    intact = sum(table.rows_intact or 0 for table in ruled)
    if compared and intact < compared:
        return (
            f"a table of which {intact} of {compared} rows survive in the text layer, "
            "so plain text loses it"
        )
    return None


def _control_share(text: str) -> float:
    """Share of characters that are control codes, replacement marks or private-use glyphs.

    A text layer whose font has no usable mapping to Unicode comes out as these.
    """
    odd = sum(
        (unicodedata.category(c) in ("Cc", "Co", "Cn") and c not in "\r\n\t") or c == "\ufffd"
        for c in text
    )
    return odd / max(1, len(text))


def _sensible_share(text: str) -> float:
    """Share of tokens that are a word in any script, or a number.

    A word is two or more characters of which at least four in five are letters, the marks
    that attach to them, or digits, which covers scripts written without spaces, scripts
    that stack marks on letters, and names such as `x12` or `B2B`. A number is digits with
    the separators numbers are written with. What is left is noise: symbols, letters mapped
    to the wrong glyphs. Counting only alphabetic words called pages of figures, and whole
    scripts, not text.

    A token that is only punctuation is not counted either way. The dots that lead to a page
    number in a table of contents are not noise, and counting them sent tables of contents
    to a vision model.
    """

    def sensible(token: str) -> bool:
        if _NUMBER.fullmatch(token):
            return True
        written = sum(unicodedata.category(c)[0] in "LMN" for c in token)
        return len(token) >= 2 and written / len(token) >= 0.8

    tokens = [stripped for token in text.split() if (stripped := token.strip(_EDGE_PUNCTUATION))]
    return sum(sensible(token) for token in tokens) / max(1, len(tokens))


def _not_text(page: Page, settings: RoutingConfig) -> str | None:
    """Why this page's text layer is not text, or None when it reads as text."""
    control = _control_share(page.text) * 100
    if control > settings.max_control_char_pct:
        return (
            f"{control:.0f}% of the text layer is control or unmapped characters, "
            "so its font does not map to text"
        )
    sensible = _sensible_share(page.text) * 100
    if sensible < settings.min_wordlike_pct:
        return (
            f"only {sensible:.0f}% of the text layer's tokens are words or numbers, "
            "so it is not text"
        )
    return None


def _typeset_over_a_background(page: Page, settings: RoutingConfig) -> bool:
    """Whether a page that is mostly picture is a page of typeset text with a picture behind it.

    Two things say so: the text is drawn, where an OCR layer over a scan is invisible, and
    there is more of it than a caption. Annual reports are laid out this way, and their pages
    were going to a vision model. When the page does not say how its text is drawn, the
    picture rule stands.
    """
    hidden = page.invisible_text_share
    return hidden is not None and hidden < 0.5 and len(page.text) >= settings.max_caption_chars


def _readable(page: Page, settings: RoutingConfig) -> bool:
    return page.text_source in ("native", "loader") and len(page.text.strip()) >= (
        settings.min_characters
    )


def _layout_route(
    page: Page,
    settings: RoutingConfig,
    image_share: float,
    mostly_picture: bool,
    text_share: float,
) -> tuple[str, str]:
    """The rules for a page whose text layer is text: its tables and how much is picture."""
    table = _table_needs_vision(page, settings.vision_for_tables)
    if table is not None:
        return "vision", table
    if (
        mostly_picture
        and text_share * 100 < settings.min_text_coverage_pct
        and not _typeset_over_a_background(page, settings)
    ):
        return (
            "vision",
            f"mostly picture ({image_share * 100:.0f}% of the page) with "
            f"{text_share * 100:.0f}% text, so the text layer is a caption",
        )
    return "text", f"a text layer covering {text_share * 100:.0f}% of the page"


def _model_route(page: Page, rules_route: str, settings: RoutingConfig) -> tuple[str, str]:
    """Text or vision for a page with a text layer, as `TextOrVision` predicts."""
    from complydoc.extraction.page_model import TextOrVision, measured_vector, page_measurements

    model = TextOrVision.load()
    quality, gain, score = model.predict(measured_vector(page_measurements(page), rules_route))
    route = "vision" if score > model.threshold(settings.model_vision_pct) else "text"
    return route, (
        f"the text layer is expected to carry {min(max(quality, 0), 1) * 100:.0f}% of the "
        f"page's words and a vision reader to add {gain:.1f} points"
    )


def _page_route(page: Page, settings: RoutingConfig) -> tuple[str, str]:
    readable = _readable(page, settings)
    image_share = _image_share(page)
    mostly_picture = image_share * 100 >= settings.picture_share_pct
    text_share = _text_share(page)

    if readable and not settings.vision:
        return "text", f"a text layer covering {text_share * 100:.0f}% of the page"

    if readable:
        broken = _not_text(page, settings)
        if broken is not None:
            return "vision", broken
        if settings.text_or_vision == "vision":
            return "vision", "every page goes to vision"
        route, reason = _layout_route(page, settings, image_share, mostly_picture, text_share)
        if settings.text_or_vision == "model":
            return _model_route(page, route, settings)
        return route, reason

    dpi = page.estimated_dpi() if mostly_picture else None
    scan = f"a scan at {dpi:.0f} dpi" if dpi is not None else "a scan" if mostly_picture else None
    if settings.vision:
        if scan is not None:
            return "vision", f"{scan} with no text layer"
        return "vision", "no usable text layer"

    if page.ocr_confidence is not None and page.ocr_confidence * 100 < settings.min_ocr_confidence:
        return (
            "ocr",
            f"no usable text layer; OCR read this page with "
            f"{page.ocr_confidence * 100:.0f}% confidence, below {settings.min_ocr_confidence:g}%, "
            "and a vision model would read it better",
        )
    if dpi is not None and dpi < settings.min_ocr_dpi:
        return (
            "ocr",
            f"{scan}, below the {settings.min_ocr_dpi:g} OCR needs, "
            "and a vision model would read it better",
        )
    if scan is not None:
        return "ocr", f"{scan} with no text layer"
    return "ocr", "no usable text layer, so the page has to be recognised"


def _choose_reader(
    document: Document,
    page: Page,
    route: str,
    settings: RoutingConfig,
    *,
    pdf: Any | None = None,
) -> tuple[str, str, str] | None:
    """The reader for `page`, its route and the reason, or None to leave the page to the rules.

    The text layer is only a candidate where the rules found text on the page.
    """
    from complydoc.extraction.page_model import (
        READERS,
        ReaderModel,
        page_measurements,
        page_vector,
        thumbnail,
    )

    try:
        image = thumbnail(document.path, page.number - 1, pdf=pdf)
    except Exception as exc:  # a page pdfium cannot draw keeps the rules' route
        _log.debug("No thumbnail for %s page %d: %s", document.path, page.number, exc)
        return None
    scores = ReaderModel.load().predict(page_vector(page_measurements(page), route, image))
    text_usable = _readable(page, settings) and _not_text(page, settings) is None
    prices = {name: settings.reader_prices.get(name, READERS[name]) for name in settings.readers}
    candidates = [name for name in prices if name != "text" or text_usable]
    if not candidates:
        return None
    best = max(candidates, key=lambda name: scores[name] - settings.points_per_cent * prices[name])
    runner_up = max(
        (name for name in candidates if name != best),
        key=lambda name: scores[name] - settings.points_per_cent * prices[name],
        default=None,
    )
    reason = f"{best} is expected to score {scores[best]:.0f} on this page at {prices[best]:g}¢"
    if runner_up is not None:
        reason += f", {runner_up} {scores[runner_up]:.0f} at {prices[runner_up]:g}¢"
    return best, "text" if best == "text" else "vision", reason


def plan_routes(document: Document, settings: RoutingConfig | None = None) -> DocumentRouting:
    """The route each page of `document` needs, with the reason for each."""
    settings = settings or RoutingConfig()
    choose = settings.vision and bool(settings.readers) and document.format == DocumentFormat.PDF
    pdf: Any | None = None
    if choose and document.pages:
        try:
            import pypdfium2 as pdfium

            pdf = pdfium.PdfDocument(str(document.path))
        except Exception as exc:
            _log.debug("Could not open %s for thumbnails: %s", document.path, exc)
    pages = []
    try:
        for page in document.pages:
            route, reason = _page_route(page, settings)
            chosen = _choose_reader(document, page, route, settings, pdf=pdf) if choose else None
            reader = None
            if chosen is not None:
                reader, route, reason = chosen
            pages.append(
                PageRoute(
                    number=page.number,
                    route=route,
                    reason=reason,
                    characters=len(page.text),
                    reader=reader,
                )
            )
    finally:
        if pdf is not None:
            pdf.close()
    return DocumentRouting(pages=pages)
