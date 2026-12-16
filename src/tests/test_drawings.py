"""Engineering drawings: text turned a quarter turn, and a title block's personal data.

Reported on 0.8.7 against drawings that could not be shared: dimensions set up the sheet
came out reversed ("51.60" as "06.15", "UNLESS OTHERWISE SPECIFIED" as "DEIFICEPS ..."),
the verdict stayed "ready", and the title block was only partly masked. These are
synthetic drawings written the way a CAD plot writes them, a glyph at a time.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

import complydoc as cd
from complydoc.extraction.extract import mask_matches
from complydoc.sensitive.scanner import masking_matches, scan_text_parts

WIDTH, HEIGHT = 1190, 842
DIMENSIONS = ["51.60", "12.98", "329.6", "UNLESS OTHERWISE SPECIFIED"]

TITLE_BLOCKS = {
    "thai": [
        "DRAW: Somchai Prasertkul",
        "CHECK: Nattaya Wongsakul",
        "ADDRESS: 99/9 Moo 4, Bang Phli, Samut Prakan 10540, Thailand",
        "TEL: 02-123-4567",
        "WEB: www.siamprecision-eng.co.th",
        "NAME DATE SIGN",
        "Somchai P. 2026-01-12 SP",
    ],
    "us": [
        "DRAWN BY: John A. Smith",
        "CHECKED BY: Emily R. Johnson",
        "TEL: (937) 555-0142",
        "WEB: acme-machining.com",
    ],
    "eu": [
        "GEZEICHNET: Jan van der Berg",
        "GEPRUEFT: Anna Müller",
        "WEB: www.berg-engineering.de",
    ],
}
PERSONAL = {
    "thai": ["Somchai", "Prasertkul", "Wongsakul", "02-123-4567", "Samut Prakan"],
    "us": ["Smith", "Johnson", "555-0142"],
    "eu": ["van der Berg", "Müller"],
}


def _drawing(path: Path, angle: int, *, backwards: bool, block: list[str] | None = None) -> Path:
    """A sheet with dimensions written a glyph at a time, optionally last glyph first."""
    sheet = canvas.Canvas(str(path), pagesize=(WIDTH, HEIGHT))
    sheet.setFont("Helvetica", 10)
    sheet.drawString(60, HEIGHT - 60, "DRAWING SHEET 1 OF 3 GENERAL ARRANGEMENT")
    for n, note in enumerate(DIMENSIONS):
        sheet.saveState()
        sheet.translate(100 + n * 40, 300)
        sheet.rotate(angle)
        places = [sheet.stringWidth(note[:k], "Helvetica", 10) for k in range(len(note))]
        order = list(reversed(range(len(note)))) if backwards else list(range(len(note)))
        for k in order:
            sheet.drawString(places[k], 0, note[k])
        sheet.restoreState()
    for row, line in enumerate(block or []):
        sheet.drawString(700, 200 - row * 16, line)
    sheet.save()
    return path


@pytest.mark.parametrize("angle", [90, 270])
@pytest.mark.parametrize("backwards", [False, True])
def test_turned_text_is_read_in_order(tmp_path, angle, backwards):
    path = _drawing(tmp_path / "d.pdf", angle, backwards=backwards)
    text = cd.extract_text(path, mask=False).text
    for note in DIMENSIONS:
        assert note in text
    for reversed_note in ("06.15", "89.21", "6.923", "DEIFICEPS"):
        assert reversed_note not in text


def test_a_drawing_with_turned_text_is_flagged(tmp_path):
    path = _drawing(tmp_path / "d.pdf", 90, backwards=True)
    report = cd.readiness_audit(path)
    areas = [limitation.area for limitation in report.limitations]
    assert "Text set at an angle" in areas
    signals = {s.id: s for s in report.documents[0].readiness.signals}
    detail = signals["page_rotation"].detail
    assert detail["turned_lines_stored_back_to_front"] == len(DIMENSIONS)


def test_an_ordinary_page_is_not_flagged(tmp_path):
    sheet = canvas.Canvas(str(tmp_path / "plain.pdf"))
    sheet.drawString(72, 700, "A plain page of ordinary text, long enough to count as a page.")
    sheet.save()
    report = cd.readiness_audit(tmp_path / "plain.pdf")
    assert "Text set at an angle" not in [limitation.area for limitation in report.limitations]


def test_a_sheet_with_a_turned_page_keeps_its_reading(tmp_path):
    sheet = canvas.Canvas(str(tmp_path / "sideways.pdf"), pagesize=(WIDTH, HEIGHT))
    sheet.setPageRotation(90)
    sheet.drawString(100, 400, "UNLESS OTHERWISE SPECIFIED")
    sheet.save()
    assert "UNLESS OTHERWISE SPECIFIED" in cd.extract_text(tmp_path / "sideways.pdf").text


@pytest.mark.parametrize("style", sorted(TITLE_BLOCKS))
def test_a_title_block_is_masked(tmp_path, style):
    path = _drawing(tmp_path / "d.pdf", 90, backwards=False, block=TITLE_BLOCKS[style])
    text = cd.extract_text(path, mask=False).text
    config = cd.load_config().sensitive
    matches, silent, _ = scan_text_parts(text, config)
    masked, _, _ = mask_matches(text, masking_matches(matches, silent), [])
    for value in PERSONAL[style]:
        assert value not in masked, f"{value!r} was left in: {masked}"
    for note in DIMENSIONS:
        assert note in masked


@pytest.mark.parametrize(
    "line", ["WEB: www.siamprecision-eng.co.th", "WEB: acme-machining.com", "https://www.gao.gov/x"]
)
def test_a_website_is_looked_for_only_when_switched_on(line):
    shipped = cd.load_config()
    switched_on = shipped.override({("sensitive", "categories", "website", "enabled"): True})
    found = [
        [m.category for m in masking_matches(*scan_text_parts(line, c.sensitive)[:2])]
        for c in (shipped, switched_on)
    ]
    assert found == [[], ["website"]]
