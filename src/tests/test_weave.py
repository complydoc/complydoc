"""The weave covers a value for good, and looks the same whatever was under it."""

import pytest
from PIL import Image, ImageChops, ImageDraw

from complydoc.utils.weave import cover_with_weave


def _page(text: str, mode: str = "RGB") -> Image.Image:
    page = Image.new("RGB", (400, 120), "white")
    ImageDraw.Draw(page).text((40, 40), text, fill="black", font_size=28)
    return page.convert(mode)


@pytest.mark.parametrize("mode", ["RGB", "L"])
@pytest.mark.parametrize("pale", [False, True])
def test_nothing_of_what_was_under_it_is_left(mode, pale):
    one, other = _page("PT50 0002 0123", mode), _page("GB29 NWBK 6016", mode)
    for page in (one, other):
        cover_with_weave(page, (30, 30, 380, 90), pale=pale)
    # Two different values, the same pixels once covered.
    assert ImageChops.difference(one, other).getbbox() is None


def test_the_pale_lines_have_nothing_dark_for_ocr_to_read():
    page = _page("PT50 0002 0123", "L")
    cover_with_weave(page, (0, 0, 400, 120), pale=True)
    assert page.getextrema()[0] > 180


def test_it_stays_within_its_box():
    page, before = _page("Total due"), _page("Total due")
    cover_with_weave(page, (60, 40, 120, 70))
    assert ImageChops.difference(page, before).getbbox() == (60, 40, 120, 70)


@pytest.mark.parametrize("box", [(-20, -20, 30, 30), (380, 100, 500, 300)])
def test_a_box_past_the_edge_is_cut_at_the_edge(box):
    page = _page("")
    cover_with_weave(page, box)
    assert page.size == (400, 120)
    assert ImageChops.difference(page, _page("")).getbbox() is not None


@pytest.mark.parametrize("box", [(500, 10, 600, 40), (20, 20, 20, 40)])
def test_a_box_with_no_area_on_the_page_changes_nothing(box):
    page = _page("Total due")
    cover_with_weave(page, box)
    assert ImageChops.difference(page, _page("Total due")).getbbox() is None
