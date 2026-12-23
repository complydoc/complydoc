"""US court opinions and clinical records, read as a US user's documents are.

Legal citations are shaped like addresses ("25 Ohio St. L. J. 449") and clinical codes
like European identifiers; neither is personal data. The HIPAA Safe Harbor identifiers
that sit beside them (an MRN, a partly masked SSN, an IP address, an account number) are.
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
    "text",
    [
        "See Note, 25 Ohio St. L. J. 449 (1964), on the privilege.",
        "Compare 12 Ariz. St. L.J. 1, and 37 Ohio St. L. Rev. 101.",
        "Weisberg, 52 Fla. St. U. L. Rev. 21 (1961).",
        "State v. Smith, 12 Ohio St. 3d 45 (1984).",
        "Cited in 47 Ohio St. 2d 231.",
    ],
)
def test_a_legal_citation_is_not_a_street_address(text):
    assert "street_address" not in _found(text)


@pytest.mark.parametrize(
    "text",
    [
        "Address: 25 Ohio St, Columbus",
        "Send it to 12 High St. London",
        "She lives at 4 Park Lane.",
    ],
)
def test_a_street_address_is_still_an_address(text):
    assert "street_address" in _found(text)


# Lines from a US unit census (synthetic), as the PDF's text layer reads them.
_HEADER = (
    "O'MORGAN, ERICA  MRN 79914378  DOB 01/06/2018\n"
    "Printed 06/09/2026 12:37 by waltoe64 from 192.168.29.53  |  Acct 37086272910  |  "
    "CONFIDENTIAL: contains PHI protected under 45 CFR 164\n"
    "Erica O'Morgan | SSN xxx-xx-1660 | W238535428 | 487-602-1391 ext. 107"
)


@pytest.mark.parametrize(
    ("category", "value"),
    [
        ("medical_record_number", "79914378"),
        ("ip_address", "192.168.29.53"),
        ("account_number", "37086272910"),
        ("us_ssn", "xxx-xx-1660"),
    ],
)
def test_the_safe_harbor_identifiers_of_a_census_header_are_found(category, value):
    assert _found(_HEADER).get(category) == [value]


@pytest.mark.parametrize(
    ("text", "category", "value"),
    [
        ("MRN: A4977576", "medical_record_number", "A4977576"),
        ("Medical record no. 849-86-0630", "medical_record_number", "849-86-0630"),
        ("Server 10.0.0.1 stopped answering.", "ip_address", "10.0.0.1"),
        ("Address: B690YZ", "uk_postcode", "B690YZ"),
        ("He moved to B69 0YZ last spring.", "uk_postcode", "B69 0YZ"),
    ],
)
def test_a_labelled_identifier_is_found(text, category, value):
    assert value in _found(text).get(category, [])


@pytest.mark.parametrize(
    ("text", "category"),
    [
        # Codes and numbers from the census rows, side by side in their columns.
        ("Johnson Group Mexico E76721174 B690YZ 05C7HK826W70V9708 RSN4266096H", "uk_postcode"),
        ("XEH154092415 10496103777 86797 Becky Field Suite 476, Barkerview ME", "fr_nir"),
        ("Hodges and Sons Guatemala A82733917 083SJX RB354XW76J3RW5052 AXN7119893F", "iban"),
        (
            "MCBRYANT, JESSICA +1 686 598 0875 Kaiser Permanente Northwest ZGP788114682 "
            "44563892709 97493 Road",
            "th_address",
        ),
        ("See section 1.2.3.4 of the act.", "ip_address"),
        ("Version 10.0.1.2 is out.", "ip_address"),
    ],
)
def test_a_us_clinical_code_is_not_a_european_identifier(text, category):
    assert category not in _found(text)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Visa card account number 4111111111111111", "card_number"),
        ("Account no. 50100123456789", "in_bank_account"),
    ],
)
def test_an_account_label_leaves_a_number_to_its_own_category(text, category):
    found = {m.category for m in cd.scan_text(text).matches}
    assert category in found
    assert "account_number" not in found
