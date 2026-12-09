"""Masking of detected values."""

from __future__ import annotations

import pytest

from complydoc.config.schema import MaskingConfig
from complydoc.extraction.extract import mask_matches
from complydoc.sensitive.base import SensitiveMatch
from complydoc.sensitive.masking import (
    carried_matches,
    found_values,
    mask_value,
    render,
    reveal_allowed,
)

CONFIG = MaskingConfig(reveal_tail_chars=4, mask_char="*", never_reveal=["card_number"])


def test_only_the_last_four_characters_survive():
    assert mask_value("4111111111111111", CONFIG) == "************1111"


def test_separators_are_preserved_so_the_shape_stays_legible():
    assert mask_value("12-34-56", CONFIG) == "**-34-56"


def test_a_short_value_is_masked_entirely():
    """Showing four of four characters would not be masking."""
    assert mask_value("ABCD", CONFIG) == "****"
    assert mask_value("AB", CONFIG) == "**"


def test_line_breaks_never_survive_into_a_report_cell():
    """A masked value goes into a table cell and must not carry layout of its own."""
    masked = mask_value("Jane\nDoe", CONFIG)
    assert "\n" not in masked
    assert masked == "**** ***"


def test_a_name_keeps_none_of_its_letters():
    """The end of a surname is still part of it, so only a tail of digits is shown."""
    assert mask_value("Chloe Adeyemi", CONFIG) == "***** *******"
    assert mask_value("Harbour Logistics Ltd", CONFIG) == "******* ********* ***"


def test_a_tail_with_letters_is_not_shown():
    assert mask_value("SW1A 1AA", CONFIG) == "**** ***"
    assert mask_value("GB82 WEST 1234 5698 7654 32", CONFIG) == "**** **** **** **** **54 32"


def test_render_masks_by_default():
    masked, revealed = render("4111111111111111", "card_number", CONFIG, reveal=False)
    assert revealed is None
    assert "4111111111111111" not in masked


def test_render_reveals_when_asked_and_permitted():
    masked, revealed = render("jane@example.com", "email_address", CONFIG, reveal=True)
    assert revealed == "jane@example.com"
    assert masked != revealed


def test_never_reveal_beats_the_reveal_flag():
    """--reveal must not be able to print a card number. Ever."""
    masked, revealed = render("4111111111111111", "card_number", CONFIG, reveal=True)
    assert revealed is None
    assert masked == "************1111"


def test_reveal_allowed_reflects_configuration():
    assert reveal_allowed("email_address", CONFIG) is True
    assert reveal_allowed("card_number", CONFIG) is False


def test_revealed_values_are_collapsed_to_one_line():
    _, revealed = render("GB82 WEST\n1234", "iban", CONFIG, reveal=True)
    assert revealed == "GB82 WEST 1234"


@pytest.mark.parametrize("tail", [0, 1, 4])
def test_tail_length_is_honoured(tail):
    config = MaskingConfig(reveal_tail_chars=tail, mask_char="*")
    masked = mask_value("1234567890", config)
    assert masked.count("*") == 10 - tail


def _name(line: int, column: int, length: int) -> SensitiveMatch:
    return SensitiveMatch(
        category="person_name",
        label="Person name",
        severity="medium",
        page=1,
        line=line,
        column=column,
        length=length,
        masked="••••• •••yemi",
        evidence="model",
    )


def test_a_value_found_in_one_reading_is_covered_in_another():
    """A model recognised the name in one reader's wording and not in the other's."""
    found_in = "Finance lead: Chloe Adeyemi"
    missed_in = "Contacts\nFinance Chloe Adeyemi, Chloe Adeyemi again"
    found = found_values(found_in, [_name(1, 14, 13)])
    assert [value for value, _ in found] == ["Chloe Adeyemi"]

    carried = carried_matches(missed_in, found)
    assert [(m.line, m.column, m.length) for m in carried] == [(2, 8, 13), (2, 23, 13)]
    covered = mask_matches(missed_in, carried)[0]
    assert "Chloe" not in covered and "Adeyemi" not in covered
    assert covered.startswith("Contacts\nFinance ")


def test_a_value_too_short_to_mean_anything_is_not_carried():
    assert found_values("Mr Li", [_name(1, 3, 2)]) == []
