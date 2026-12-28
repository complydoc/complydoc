"""Identifiers outside the UK.

Valid numbers are published examples or synthetic numbers built with each
identifier's own check rule; each invalid number changes one digit.
"""

from __future__ import annotations

import pytest

import complydoc as cd
from complydoc.sensitive import validators as v
from tests.helpers import FIXTURES


def change_last_digit(value: str) -> str:
    index = max(i for i, c in enumerate(value) if c.isdigit())
    return value[:index] + str((int(value[index]) + 1) % 10) + value[index + 1 :]


VALID = [
    (v.it_codice_fiscale, "RSSMRA85T10A562S"),
    (v.be_national_number, "85.07.30-033.28"),
    (v.pl_pesel, "44051401359"),
    (v.se_personnummer, "811228-9874"),
    (v.no_fnr, "010190 10046"),
    (v.fi_hetu, "131052-308T"),
    (v.ch_ahv, "756.1234.5678.97"),
    (v.br_cpf, "529.982.247-25"),
    (v.br_cnpj, "11.222.333/0001-81"),
    (v.ca_sin, "130 692 544"),
    (v.au_tfn, "123 456 782"),
    (v.fr_siren, "732 829 320"),
    (v.fr_siren, "732829320"),
    (v.fr_siret, "732 829 320 00074"),
    (v.fr_siret, "73282932000074"),
    (v.fr_siret, "356 000 000 00048"),
    (v.au_abn, "51 824 753 556"),
    (v.tr_tckn, "10000000146"),
    (v.tr_vkn, "1234567890"),
    (v.tr_vkn, "0123456789"),
]


@pytest.mark.parametrize(("checker", "value"), VALID, ids=lambda x: getattr(x, "__name__", x))
def test_published_examples_pass_and_a_changed_digit_fails(checker, value):
    assert checker(value) is True
    assert checker(change_last_digit(value)) is False


def test_norwegian_h_number_passes_and_a_month_past_52_fails():
    # 010190 100 46 with 40 added to the month (41) and both check digits recomputed.
    assert v.no_fnr("014190 10029") is True
    # Same digits with the month at 53, check digits recomputed: only the month is wrong.
    assert v.no_fnr("015390 10057") is False


@pytest.mark.parametrize("sign", ["+", "-", "Y", "U", "A", "F"])
def test_finnish_century_signs_are_accepted_and_others_rejected(sign):
    body = "131052" + sign + "308"
    check = "0123456789ABCDEFHJKLMNPRSTUVWXY"[131052308 % 31]
    assert v.fi_hetu(body + check) is True
    assert v.fi_hetu("131052G308" + check) is False


def test_verhoeff_rejects_a_single_digit_change():
    number = "234123412346"
    assert v.verhoeff(number) is True
    assert v.in_aadhaar(number) is True
    assert v.in_aadhaar(change_last_digit(number)) is False
    assert v.in_aadhaar("134123412346") is False, "Aadhaar never starts with 0 or 1"


@pytest.mark.parametrize(
    ("checker", "value", "expected"),
    [
        (v.e164_phone, "+351 21 123 4567", True),
        (v.e164_phone, "+44 20 7946 0958", False),
        (v.e164_phone, "+1 23", False),
        (v.nanp_phone, "(415) 555-0172", True),
        (v.nanp_phone, "(115) 555-0172", False),
        (v.ca_sin, "046 454 286", False),
        (v.dk_cpr, "010190-1234", True),
        (v.dk_cpr, "320190-1234", False),
        (v.no_fnr, "320190 10046", False),
        (v.fi_hetu, "131052-308U", False),
        (v.fi_hetu, "131052*308T", False),
        (v.fi_hetu, "311152-308T", False),
        (v.fi_hetu, "290201-308T", False),
        (v.fi_hetu, "131052-30T", False),
        (v.in_pan, "ABCPE1234F", True),
        (v.in_pan, "ABCXE1234F", False),
        (v.in_gstin, "27AAPFU0939F1ZV", True),
        (v.in_gstin, "97AAPFU0939F1ZO", True),
        (v.in_gstin, "27AAPFU0939F1ZW", False),
        (v.in_gstin, "99AAPFU0939F1ZV", False),
        (v.in_gstin, "27AAXFU0939F1Z3", False),
        (v.in_ifsc, "HDFC0001234", True),
        (v.in_ifsc, "HDFC1001234", False),
        (v.bic_swift, "DEUTDEFF", True),
        (v.bic_swift, "COBADEFFXXX", True),
        (v.bic_swift, "BARCGB22", True),
        (v.bic_swift, "CHASUS33XXX", True),
        (v.bic_swift, "DEUTZZFF", False),
        (v.bic_swift, "BARCXX22", False),
        (v.bic_swift, "COBA99FFXXX", False),
        (v.bic_swift, "DEUTDEF", False),
        (v.bic_swift, "DEUTDEFFXX", False),
        (v.bic_swift, "DEUTDEFFXXXX", False),
        (v.bic_swift, "deutdeff", False),
        (v.bic_swift, "1234DEFF", False),
        (v.pk_cnic, "35202-1234567-1", True),
        (v.pk_cnic, "85202-1234567-1", False),
        (v.pk_cnic, "3520-21234567-1", True),
        (v.pk_cnic, "35202-123456-1", False),
        (v.se_personnummer, "811268-9874", False),
        (v.br_cpf, "111.111.111-11", False),
        (v.fr_siren, "000000000", False),
        (v.fr_siren, "732829321", False),
        (v.fr_siret, "73282932000075", False),
        (v.fr_siret, "35600000000010", True),  # La Poste secondary: digit sum 15 % 5 == 0
        (v.fr_siret, "35600000000011", False),  # La Poste secondary: digit sum 16 % 5 != 0
        (v.fr_siret, "35600000000049", False),  # La Poste head office invalid Luhn
        (v.fr_siret, "73282932100074", False),  # Invalid SIREN prefix
        (v.tr_tckn, "99999999990", True),  # foreign residents start with 99
        (v.tr_tckn, "10000000157", False),  # tenth digit wrong, the last fits it
        (v.tr_tckn, "00000000000", False),
        (v.tr_tckn, "1000000014", False),
        (v.tr_vkn, "0000000000", False),
        (v.tr_vkn, "123456789", False),
    ],
)
def test_format_rules(checker, value, expected):
    assert checker(value) is expected


@pytest.mark.parametrize(
    ("category", "text"),
    [
        ("international_phone", "Contacto: +351 21 123 4567."),
        ("us_phone", "Phone: (415) 555-0172"),
        ("us_phone", "Telephone: (415) 555-0172"),
        ("pt_phone", "Telephone: 912 345 678"),
        ("us_zip_code", "Springfield, IL, ZIP code 62704"),
        ("ca_postal_code", "Ottawa ON K1A 0B1"),
        ("eu_postal_code", "Código postal 1100-148 Lisboa"),
        ("eu_postal_code", "PLZ 10115 Berlin"),
        ("br_cep", "CEP: 01310-100 São Paulo"),
        ("it_codice_fiscale", "Codice fiscale RSSMRA85T10A562S"),
        ("be_national_number", "Rijksregisternummer: 85.07.30-033.28"),
        ("pl_pesel", "PESEL: 44051401359"),
        ("se_personnummer", "Personnummer 811228-9874"),
        ("dk_cpr", "CPR-nummer: 010190-1234"),
        ("no_fnr", "Fødselsnummer: 010190 10046"),
        ("fi_hetu", "Henkilötunnus: 131052-308T"),
        ("ch_ahv", "AHV-Nr. 756.1234.5678.97"),
        ("br_cpf", "CPF 529.982.247-25"),
        ("br_cnpj", "CNPJ 11.222.333/0001-81"),
        ("in_aadhaar", "Aadhaar: 2341 2341 2346"),
        ("in_pan", "PAN number ABCPE1234F"),
        ("in_gstin", "GSTIN: 27AAPFU0939F1ZV"),
        ("in_ifsc", "IFSC: HDFC0001234"),
        ("bic_swift", "BIC: COBADEFFXXX"),
        ("bic_swift", "SWIFT code DEUTDEFF"),
        ("bic_swift", "SWIFT/BIC: BARCGB22"),
        ("bic_swift", "BIC/SWIFT: CHASUS33XXX"),
        ("bic_swift", "BIC code HSBCGB2L"),
        ("in_bank_account", "A/c No. 50100123456789"),
        ("in_bank_account", "Pay to 9988776655443, IFSC ICIC0009999"),
        ("pk_cnic", "Holder 35202-1234567-1"),
        ("pk_cnic", "CNIC No. 3520212345671"),
        ("pk_ntn", "NTN: 1234567-8"),
        ("passport_number", "Passport No: AB1234567"),
        ("street_address", "House No. 12, Street 5, Gulberg III, Lahore 54660, Pakistan"),
        ("ca_sin", "Social insurance number 130 692 544"),
        ("au_tfn", "Tax file number: 123 456 782"),
        ("fr_siren", "SIREN: 732 829 320"),
        ("fr_siren", "SIREN 732829320"),
        ("fr_siren", "RCS Paris B 732 829 320"),
        ("fr_siret", "SIRET: 732 829 320 00074"),
        ("fr_siret", "SIRET 73282932000074"),
        ("fr_siret", "SIRET: 356 000 000 00010"),
        ("fr_siret", "RCS Paris 732 829 320 00074"),
        ("au_abn", "ABN 51 824 753 556"),
        ("au_abn", "Australian Business Number: 51824753556"),
        ("au_medicare", "Medicare number: 2123 45670 1"),
        ("au_medicare", "Medicare card 2123456701/1"),
        ("tr_tckn", "T.C. Kimlik No: 10000000146"),
        ("tr_tckn", "T.C. KİMLİK NO: 10000000146"),
        ("tr_tckn", "YABANCI KİMLİK NO: 99999999990"),
        ("tr_tckn", "Personel 10000000146"),
        ("tr_vkn", "VKN: 1234567890"),
        ("tr_vkn", "Vergi No: 123 456 7890"),
        ("tr_vkn", "Vergi Dairesi: Beşiktaş 1234567890"),
        ("tr_vkn", "Beşiktaş V.D. 1234567890"),
        ("street_address", "Morada: Rua Augusta, 12"),
        ("street_address", "Adresse : 12 rue de la Paix"),
        ("street_address", "Anschrift: Hauptstraße 5"),
        ("date_of_birth", "Data de nascimento: 15/03/1985"),
        ("date_of_birth", "Geburtsdatum 1985-03-15"),
    ],
)
def test_each_identifier_is_found_in_text(category, text):
    found = {m.category for m in cd.scan_text(text).matches}
    assert category in found, found


@pytest.mark.parametrize(
    "text",
    [
        "Order 44051401359 shipped on 2026-03-15.",
        "Invoice total 12345 units.",
        "Reference 046 454 286 for the delivery.",
        "Room 2341 2341 2346 is booked.",
        "Order 732 829 320 processed.",
        "Batch 73282932000074 completed.",
        "Order 51 824 753 556 shipped.",
        "Room 2123 45670 1 is booked.",
        "Kargo 1234567890 teslim edildi.",
    ],
)
def test_bare_numbers_without_a_label_are_not_reported(text):
    found = {m.category for m in cd.scan_text(text).matches}
    assert not found & {
        "pl_pesel",
        "eu_postal_code",
        "ca_sin",
        "au_tfn",
        "au_abn",
        "au_medicare",
        "tr_vkn",
        "in_aadhaar",
        "us_zip_code",
        "fr_siren",
        "fr_siret",
    }


@pytest.mark.parametrize("sep", [" ", "-", ".", ""])
def test_a_norwegian_identifier_is_found_with_any_usual_separator(sep):
    found = {m.category for m in cd.scan_text(f"Fødselsnummer: 010190{sep}10046").matches}
    assert "no_fnr" in found


@pytest.mark.parametrize("sep", ["+", ",", "("])
def test_a_norwegian_identifier_is_not_read_across_other_characters(sep):
    # The separator is a space, a hyphen or a full stop: not a range of characters between them.
    found = {m.category for m in cd.scan_text(f"Fødselsnummer: 010190{sep}10046").matches}
    assert "no_fnr" not in found


def test_a_document_with_a_norwegian_identifier_is_flagged():
    report = cd.security_audit(FIXTURES / "contract_no.pdf")
    [document] = report.documents
    assert document.sensitive is not None
    assert document.sensitive.counts_by_category.get("no_fnr") == 1
    match = next(m for m in document.sensitive.matches if m.category == "no_fnr")
    assert match.page == 1


@pytest.mark.parametrize("wrap", ["\n", "\r\n", " \n"])
def test_an_iban_wrapped_onto_the_next_line_is_found_whole(wrap: str):
    """A narrow column breaks an IBAN between two groups. Found whole, it is the same
    account as the IBAN written on one line, so `complydoc find` traces both."""
    from complydoc.fingerprint import identifier_fingerprint

    text = f"Bitte überweisen Sie auf das Konto IBAN DE89 3704 0044{wrap}0532 0130 00. Danke."
    (match,) = [m for m in cd.scan_text(text).matches if m.category == "iban"]
    assert match.fingerprint == identifier_fingerprint("iban", "DE89 3704 0044 0532 0130 00")


def test_an_iban_at_a_line_end_keeps_the_next_line_out_of_it():
    from complydoc.fingerprint import identifier_fingerprint

    text = (
        "IBAN: GB82 WEST 1234 5698 7654 32\n2026 annual fee\n"
        "IBAN ES91 2100 0418 4502 0005 1332\n2026"
    )
    found = {m.fingerprint for m in cd.scan_text(text).matches if m.category == "iban"}
    assert found == {
        identifier_fingerprint("iban", "GB82WEST12345698765432"),
        identifier_fingerprint("iban", "ES9121000418450200051332"),
    }


@pytest.mark.parametrize("wrap", ["\n", "\r\n", " \n"])
def test_an_iban_wrapped_onto_the_next_line_is_masked_on_both(wrap: str):
    """Found whole across the break, it is covered whole: no digit of it stays on either
    line, and the lines and the text's length are as they were. Only the IBAN is asserted
    on: with a name model installed, words around it may be covered too."""
    text = f"IBAN DE89 3704 0044{wrap}0532 0130 00. Danke."
    masked = cd.mask_text(text).text
    assert len(masked) == len(text)
    assert masked.count("\n") == text.count("\n")
    assert "3704" not in masked
    assert "0532" not in masked
    assert "••30 00." in masked


def test_a_wrapped_iban_is_masked_in_the_page_text_an_audit_keeps(tmp_path):
    page = "Konto:\nIBAN: DE89 3704 0044\n0532 0130 00\nBIC: COBADEFFXXX\n"
    (tmp_path / "invoice.txt").write_text(page, encoding="utf-8")
    report = cd.security_audit(tmp_path, extracted_text=True)
    [document] = report.documents
    [kept] = document.extracted_text
    assert len(kept.text) == len(page)
    assert "3704" not in kept.text
    assert "0532" not in kept.text
    assert kept.text.splitlines()[3].startswith("BIC: ")


def test_an_indian_invoice_reads_as_its_tax_and_bank_identifiers_not_a_card():
    # OCR runs an invoice onto one line. "PAN:" there is the tax number, and the account
    # number beside "A/c" passes Luhn and a Maestro prefix by chance.
    text = (
        "TAX INVOICE GSTIN: 27AAPFU0939F1ZV PAN: AAPFU0939F TOTAL DUE INR 1,41,600.00 "
        "Remit to: HDFC Bank A/c 50100123456789 IFSC HDFC0001234"
    )
    found = {m.category for m in cd.scan_text(text).matches}
    # A name model, where one is installed, also finds the bank's name.
    assert found >= {"in_gstin", "in_pan", "in_bank_account", "in_ifsc"}, found
    assert "card_number" not in found


@pytest.mark.parametrize(
    "text",
    [
        "Visa card 4111111111111111",
        "PAN 4111111111111111",
        "Card no 4111 1111 1111 1111",
        "Visa card account number 4111111111111111",
    ],
)
def test_a_card_beside_a_card_word_is_still_a_card(text):
    assert "card_number" in {m.category for m in cd.scan_text(text).matches}


@pytest.mark.parametrize(
    "text", ["Order 501001234567 shipped", "Total 1,41,600.00", "Invoice INV-2026-0417"]
)
def test_unlabelled_numbers_are_not_indian_bank_accounts(text):
    assert "in_bank_account" not in {m.category for m in cd.scan_text(text).matches}


def test_a_pakistani_contract_masks_its_identity_tax_and_travel_numbers():
    text = (
        "SERVICE AGREEMENT\n"
        "CNIC: 35202-1234567-1\n"
        "Passport No: AB1234567\n"
        "NTN: 1234567-8\n"
        "Address: House No. 12, Street 5, Block C, Gulberg III, Lahore 54660, Pakistan\n"
    )
    found = {m.category for m in cd.scan_text(text).matches}
    assert found >= {"pk_cnic", "passport_number", "pk_ntn", "street_address"}, found


@pytest.mark.parametrize(
    "text",
    [
        "Order 35202-1234567-1 shipped",
        "Invoice 3520212345671 total",
        "Part no 1234567-8",
        "Model AB1234567 spare",
        "House No. 4, total 12500 units",
    ],
)
def test_numbers_shaped_like_pakistani_identifiers_are_left_alone(text):
    assert not {m.category for m in cd.scan_text(text).matches}


def test_french_siret_does_not_also_emit_siren_and_rejects_bad_checksum():
    siret_found = {m.category for m in cd.scan_text("SIRET: 732 829 320 00074").matches}
    assert "fr_siret" in siret_found
    assert "fr_siren" not in siret_found
    assert "fr_siren" not in {m.category for m in cd.scan_text("SIREN: 732 829 321").matches}
    assert "fr_siret" not in {m.category for m in cd.scan_text("SIRET: 732 829 320 00075").matches}


@pytest.mark.parametrize(
    "text",
    [
        "PRODUCTS delivered on schedule",
        "CUSTOMER ORDER123 shipped",
        "DEUTDEFF without any label",
        "COBADEFFXXX reference code",
        "BIC: DEUTZZFF invalid country",
        "SWIFT: BARCXX22XXX invalid country",
        "BANK DEPOSITS",
        "BANK CHECKING",
        "BANK BALANCES AND INTEREST",
        "MORTGAGE HOLDINGS BRANCHES",
        "BUSINESS DOCUMENT CUSTOMER",
        "Sort code 12-34-56 / DEPOSITS",
        "Routing 021000021 CHECKING",
    ],
)
def test_non_banking_strings_and_invalid_bic_codes_are_left_alone(text):
    assert "bic_swift" not in {m.category for m in cd.scan_text(text).matches}


def test_an_abn_with_a_first_digit_of_zero_is_not_an_abn():
    assert v.au_abn("01 824 753 556") is False
    assert v.au_abn("51 824 753 55") is False


@pytest.mark.parametrize("value", ["2123 45670 1", "2123456701", "2123 45670 1 1", "21234567011"])
def test_a_medicare_number_passes_with_or_without_its_individual_reference(value):
    assert v.au_medicare(value) is True


@pytest.mark.parametrize(
    "value",
    [
        "2123 45671 1",
        "1123 45670 1",
        "7123 45670 1",
        "2123 45670 0",
        "2123 45670 0 1",
        "2123 45670 1 0",
        "2123 4567 1",
        "2123 45670 1 12",
    ],
)
def test_a_medicare_number_with_a_wrong_digit_or_length_fails(value):
    assert v.au_medicare(value) is False


def test_an_australian_record_masks_its_business_tax_and_medicare_numbers():
    text = (
        "TAX INVOICE\n"
        "Supplier ABN: 51 824 753 556\n"
        "Employee tax file number: 123 456 782\n"
        "Medicare number: 2123 45670 1\n"
    )
    found = {m.category for m in cd.scan_text(text).matches}
    assert found >= {"au_abn", "au_tfn", "au_medicare"}, found


@pytest.mark.parametrize(
    ("category", "text"),
    [("au_abn", "ABN 51 824 753 556"), ("au_medicare", "Medicare number: 2123 45670 1")],
)
def test_an_australian_number_beside_its_label_is_confirmed_by_its_check_digit(category, text):
    found = [m for m in cd.scan_text(text).matches if m.category == category]
    assert len(found) == 1
    assert found[0].evidence == "confirmed"
    assert found[0].validators_passed == [category]


@pytest.mark.parametrize(
    "text",
    [
        "ABN 51 824 753 557",
        "Medicare number: 2123 45671 1",
        "Medicare number: 2123 45670 0",
        "Abnormal reading 51 824 753 556",
        "Invoice 51 824 753 556, ABN pending",
    ],
)
def test_numbers_shaped_like_australian_identifiers_are_left_alone(text):
    found = {m.category for m in cd.scan_text(text).matches}
    assert not found & {"au_abn", "au_medicare"}, found


@pytest.mark.parametrize(
    ("term", "text"),
    [
        ("vergi kimlik", "VERGİ KİMLİK NUMARASI: 1234567890"),
        ("vergi numarası", "VERGİ NUMARASI: 1234567890"),  # noqa: RUF001
        ("vergi dairesi", "VERGİ DAİRESİ: KADIKÖY 1234567890"),
    ],
)
def test_a_turkish_label_in_capitals_is_read_with_its_dotted_and_dotless_i(term, text):
    [match] = [m for m in cd.scan_text(text).matches if m.category == "tr_vkn"]
    assert match.evidence == "confirmed"
    assert match.context_term == term


@pytest.mark.parametrize(
    "text",
    [
        "Fatura No: 1234567890",
        "Vergi Dairesi: Beşiktaş Fatura No: 1234567890",
        "VKN: 1234567891",
        "Vergi Dairesi: Beşiktaş Faks: 0 212 555 1234",
        "Dhr. J. v.d. Berg, 0612345605",
        "T.C. Kimlik No: 10000000147",
    ],
)
def test_numbers_shaped_like_turkish_identifiers_are_left_alone(text):
    found = {m.category for m in cd.scan_text(text).matches}
    assert not found & {"tr_tckn", "tr_vkn"}, found
