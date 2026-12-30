"""Safe copies of PDFs: metadata stripped, and optionally the text layer with it.

A PDF draws its text at coordinates rather than storing a stream of characters,
so there is no place to write a masked value back into without laying the page
out again. Two things are offered instead, and the difference between them is
stated plainly on the result, because a copy that looks redacted and is not is
worse than no copy.

Drawing black rectangles over words is never done here. The rectangle is an
annotation painted above the page; the characters stay in the content stream,
where selecting the area, copying it, or reading the file with any library
returns them in full.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from complydoc.cleaning import CleanChange, CleanResult
from complydoc.config.schema import Config

__all__ = ["clean_pdf_file"]

_KEPT_TEXT_NOTE = (
    "The text layer is unchanged: identifiers in the page text are still there, "
    "in full. Pass rasterise to render the pages to images and rebuild the file "
    "without it."
)
_RASTER_NOTE = (
    "Every page was rendered to an image and the file rebuilt from those, so no "
    "text layer survives. Nothing in the copy can be selected, searched or read "
    "by a text extractor, and a model reading it needs OCR or vision."
)
_REDACT_NOTE = (
    "Detected identifiers were painted over with an opaque pattern on rasterised "
    "page images and the PDF was rebuilt without a text layer or metadata."
)


def clean_pdf_file(
    source: Path,
    target: Path,
    settings: Config,
    *,
    rasterise: bool = False,
    redact: bool = False,
) -> CleanResult:
    result = CleanResult(source=source, format="pdf")
    try:
        if redact:
            _redact_and_rasterise(source, target, settings, result)
        elif rasterise:
            _rasterise(source, target, result)
        else:
            _strip_metadata(source, target, result)
    except Exception as exc:
        result.output = None
        result.skipped = f"the file could not be rewritten ({type(exc).__name__}: {exc})"
        target.unlink(missing_ok=True)
    return result


def _strip_metadata(source: Path, target: Path, result: CleanResult) -> None:
    import pypdf

    reader = pypdf.PdfReader(str(source))
    # An encrypted file that will not open has nothing that can be copied.
    if reader.is_encrypted and not reader.decrypt(""):
        result.skipped = "the file is encrypted"
        return

    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)

    existing = dict(reader.metadata or {})
    writer.add_metadata({})
    with target.open("wb") as handle:
        writer.write(handle)

    result.output = target
    result.metadata_removed = sorted(str(key).lstrip("/") for key in existing)
    result.notes.append(_KEPT_TEXT_NOTE)


def _rasterise(source: Path, target: Path, result: CleanResult) -> None:
    import pypdf
    import pypdfium2 as pdfium
    from PIL import Image

    document = pdfium.PdfDocument(str(source))
    pages: list[Image.Image] = []
    try:
        for index in range(len(document)):
            page = document[index]
            pages.append(page.render(scale=150 / 72).to_pil().convert("RGB"))
    finally:
        document.close()

    if not pages:
        result.skipped = "the file has no pages to render"
        return

    pages[0].save(target, "PDF", resolution=150.0, save_all=len(pages) > 1, append_images=pages[1:])

    reader = pypdf.PdfReader(str(source))
    result.output = target
    result.metadata_removed = sorted(str(key).lstrip("/") for key in dict(reader.metadata or {}))
    result.notes.append(_RASTER_NOTE)


def _word_stream(words: list[dict[str, Any]]) -> tuple[str, list[tuple[int, int, dict[str, Any]]]]:
    parts: list[str] = []
    spans: list[tuple[int, int, dict[str, Any]]] = []
    cursor = 0
    for word in words:
        token = str(word.get("text", ""))
        if not token:
            continue
        if parts:
            parts.append(" ")
            cursor += 1
        start = cursor
        parts.append(token)
        cursor += len(token)
        spans.append((start, cursor, word))
    return "".join(parts), spans


def _redact_and_rasterise(
    source: Path, target: Path, settings: Config, result: CleanResult
) -> None:
    import pdfplumber
    import pypdf
    import pypdfium2 as pdfium
    from PIL import Image

    from complydoc.sensitive.scanner import scan_text
    from complydoc.utils.weave import cover_with_weave

    dpi = 150.0
    scale = dpi / 72.0
    pad_px = 2

    document = pdfium.PdfDocument(str(source))
    pages: list[Image.Image] = []
    try:
        with pdfplumber.open(str(source)) as plumber:
            for index in range(len(document)):
                img = document[index].render(scale=scale).to_pil().convert("RGB")
                if index < len(plumber.pages):
                    p_page = plumber.pages[index]
                    words = p_page.extract_words(keep_blank_chars=False, use_text_flow=True) or []
                    stream, word_spans = _word_stream(words)
                    if stream:
                        matches, unavailable = scan_text(stream, settings.sensitive)
                        result.unscanned_categories.update(unavailable)
                        width, height = img.size
                        for match in matches:
                            m_start = max(0, match.column)
                            m_end = m_start + match.length
                            strips: list[tuple[int, int, int, int]] = []
                            for w_start, w_end, word in word_spans:
                                if w_end <= m_start or w_start >= m_end:
                                    continue
                                x0 = max(0, int(float(word["x0"]) * scale) - pad_px)
                                y0 = max(0, int(float(word["top"]) * scale) - pad_px)
                                x1 = min(width, int(float(word["x1"]) * scale) + pad_px)
                                y1 = min(height, int(float(word["bottom"]) * scale) + pad_px)
                                last = strips[-1] if strips else None
                                if last and last[2] <= x1 and y0 < last[3] and last[1] < y1:
                                    # The next word on the line: one strip, with the gap in it.
                                    strips[-1] = (
                                        min(last[0], x0),
                                        min(last[1], y0),
                                        x1,
                                        max(last[3], y1),
                                    )
                                else:
                                    strips.append((x0, y0, x1, y1))
                            for strip in strips:
                                cover_with_weave(img, strip, pale=True)
                            if strips:
                                result.masked += 1
                                if match.evidence == "confirmed":
                                    result.masked_confirmed += 1
                                result.changes.append(
                                    CleanChange(
                                        category=match.category,
                                        label=match.label,
                                        masked=match.masked,
                                        where=f"page {index + 1}",
                                    )
                                )
                pages.append(img)
    finally:
        document.close()

    if not pages:
        result.skipped = "the file has no pages to render"
        return

    pages[0].save(target, "PDF", resolution=dpi, save_all=len(pages) > 1, append_images=pages[1:])

    reader = pypdf.PdfReader(str(source))
    result.output = target
    result.metadata_removed = sorted(str(key).lstrip("/") for key in dict(reader.metadata or {}))
    result.notes.append(_REDACT_NOTE)
