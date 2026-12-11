"""A table saved as a picture on a page that has text is read when asked, and only then."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from complydoc.ingest import ocr
from complydoc.ingest.base import IngestOptions
from complydoc.ingest.pdf import PdfLoader

TEXT = "The annual report states the results of the year in the paragraphs below."


def _pdf(path: Path) -> Path:
    picture = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(picture).rectangle((20, 20, 380, 280), outline="black", width=4)
    buffer = io.BytesIO()
    picture.save(buffer, "PNG")
    buffer.seek(0)
    c = canvas.Canvas(str(path), pagesize=A4)
    c.drawString(60, 790, TEXT)
    c.drawImage(ImageReader(buffer), 60, 300, width=475, height=356)
    c.save()
    return path


@pytest.fixture
def fake_ocr(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    seen: list[tuple[int, int]] = []

    def run(image: Image.Image) -> SimpleNamespace:
        seen.append(image.size)
        return SimpleNamespace(text="Revenue 1,200 | Cost 800", confidence=0.9)

    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(ocr, "run", run)
    monkeypatch.setattr(ocr, "last_seconds", lambda: 0.0)
    return seen


def _read(path: Path, **options: object):
    return PdfLoader().load(path, IngestOptions(**options))


def test_the_picture_is_read_and_added_after_the_text(tmp_path: Path, fake_ocr) -> None:
    page = _read(_pdf(tmp_path / "a.pdf"), ocr=True, ocr_pictures=True).pages[0]
    assert page.text.startswith(TEXT)
    assert page.text.rstrip().endswith("Revenue 1,200 | Cost 800")
    assert page.picture_text == "Revenue 1,200 | Cost 800"
    assert page.text_source == "native"
    assert len(fake_ocr) == 1
    assert fake_ocr[0][0] > 500  # the cropped picture, not the whole page


def test_pictures_are_left_alone_by_default(tmp_path: Path, fake_ocr) -> None:
    document = _read(_pdf(tmp_path / "b.pdf"), ocr=True)
    assert document.pages[0].text.strip() == TEXT
    assert fake_ocr == []
    assert any("hold pictures" in w for w in document.load_warnings)


def test_a_page_whose_pictures_were_read_is_not_warned_about(tmp_path: Path, fake_ocr) -> None:
    document = _read(_pdf(tmp_path / "c.pdf"), ocr=True, ocr_pictures=True)
    assert not any("hold pictures" in w for w in document.load_warnings)
