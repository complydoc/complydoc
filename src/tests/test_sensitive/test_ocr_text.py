"""Identifiers in text as OCR reads a tight scan: words run together, a letter read as a digit.

Each line is what RapidOCR read from a scanned UK complaint letter. The label and the value
touch ("dateofbirth02/09/2014"), the value touches the next word ("07700900123Landline"),
and "sort" comes out as "s0rt". A person reading the scan sees every one of these.
"""

from __future__ import annotations

import pytest

import complydoc as cd


def _found(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for match in cd.scan_text(text, reveal=True).matches:
        found.setdefault(match.category, []).append(match.revealed or "")
    return found


@pytest.mark.parametrize(
    ("category", "text", "value"),
    [
        (
            "date_of_birth",
            "Complainant:MrsMargaret Holloway,date of birth14March1981",
            "14March1981",
        ),
        (
            "date_of_birth",
            "Child:OliverHolloway,dateofbirth02/09/2014,NHSnumber9434765919",
            "02/09/2014",
        ),
        ("uk_nhs_number", "Child:OliverHolloway,dateofbirth02/09/2014,NHSnumber9434765919", ""),
        ("phone_number", "Phone:07700900123Landline:01134960182", "07700900123"),
        ("sort_code", "IBANGB82WEST12345698765432,s0rtcode12-34-56,account98765432.", "12-34-56"),
        ("card_number", "5.Arefundwasmade tocard4111111111111111on3October2024.", ""),
    ],
)
def test_an_identifier_run_into_its_label_by_ocr_is_found(category, text, value):
    found = _found(text)
    assert category in found, found
    if value:
        assert any(value in got for got in found[category]), found[category]


@pytest.mark.parametrize(
    "text",
    [
        "Order ref ABC07700900123Z shipped.",
        "Serial 4111111111111111X",
        "Born in 1981, she moved to Leeds.",
        "The invoice is dated 02/09/2014.",
    ],
)
def test_numbers_run_into_other_words_are_left_alone(text):
    found = _found(text)
    assert not set(found) & {"phone_number", "card_number", "date_of_birth"}, found


@pytest.mark.parametrize(
    ("category", "text", "value"),
    [
        ("bank_account_number", "AccountNumber: 21823016", "21823016"),
        ("bank_account_number", "AccountNumber21823016", "21823016"),
        ("bank_account_number", "BankAccount: 21823016", "21823016"),
        ("in_bank_account", "Redwater Bank\nAccount 897530172\nSWIFT: SYEWTNPV", "897530172"),
        ("account_number", "WIRE TRANSFERS TO: WELLS FARGO BANK\nACCT 4522-020841", "4522-020841"),
        ("in_bank_account", "Account number: 4522-020841", "4522-020841"),
    ],
)
def test_invoice_bank_account_formats_and_joined_labels_are_found(category, text, value):
    found = _found(text)
    assert value in found.get(category, []), found


@pytest.mark.parametrize(
    "text",
    [
        "INVOICE NUMBER 44273107",
        "YOUR P.O. NUMBER 1000021496",
        "INVOICE DATE 18-Jun-2018",
        "Dallas TX 75320-3448",
        "Order 14724557",
    ],
)
def test_invoice_references_and_dates_are_not_bank_accounts(text):
    found = _found(text)
    assert not set(found) & {"bank_account_number", "in_bank_account", "account_number"}, found
