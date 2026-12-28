"""Checksum and format validators.

A regex alone produces far too many false positives on business documents, which
are full of reference numbers that look like identifiers. These run after the
regex and discard anything that fails, so the counts in the report mean
something.
"""

from __future__ import annotations

import base64
import binascii
import datetime as dt
import json
import math
import re
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from complydoc.config.schema import CheckConfig

__all__ = [
    "FORMAT_ONLY",
    "VALIDATORS",
    "declared",
    "iban_mod97",
    "luhn",
    "validate",
    "vat_mod97",
]

FORMAT_ONLY: frozenset[str] = frozenset(
    {
        "sort_code",
        "uk_postcode",
        "uk_phone",
        "plausible_dob",
        "in_pan",
        "in_ifsc",
        "bic_swift",
        "pk_cnic",
        "card_issuer",
        "card_grouping",
        "dk_cpr",
        "e164_phone",
        "eu_vat",
        "nanp_phone",
        "ni_prefix",
        "us_ein",
        "us_ssn",
        "ipv4",
        "real_secret",
    }
)
"""Validators that check a shape rather than compute a check digit.

Most formats here carry a checksum, and passing one is close to proof: a card
number that satisfies Luhn and an issuer prefix is a card number. These
establish much less. A phone number, a VAT number outside the UK, a US social
security or employer number and a Danish CPR have no check digit at all, and
were once counted as if they had: a run of digits in a table of results came
out `confirmed`. Six digits that are not all the same is what a sort code
looks like, and `plausible_dob` asks only whether a date could belong to someone
alive, which every contract date also is. Reporting those as `confirmed` said a
checksum had passed when none exists, so they earn a tier from what sits near
them instead.
"""

# Neither of these letters may start a National Insurance prefix, and a handful
# of two-letter pairs are administratively reserved.
_NI_INVALID_FIRST = set("DFIQUV")
_NI_INVALID_SECOND = set("DFIOQUV")
_NI_RESERVED_PAIRS = {"BG", "GB", "NK", "KN", "TN", "NT", "ZZ"}

_UK_POSTCODE = re.compile(
    r"^(GIR ?0AA|[A-PR-UWYZ]([0-9]{1,2}|([A-HK-Y][0-9]([0-9ABEHMNPRV-Y])?)"
    r"|[0-9][A-HJKPS-UW]) ?[0-9][ABD-HJLNP-UW-Z]{2})$",
    re.IGNORECASE,
)

_VALID_UK_PHONE_PREFIXES = ("01", "02", "03", "05", "07", "08", "09")


def _digits(value: str) -> str:
    return "".join(c for c in value if c.isdigit())


def _luhn_valid(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        digit = int(char)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def luhn(value: str) -> bool:
    """The Luhn checksum used by payment cards, on 12 to 19 digits."""
    digits = _digits(value)
    return 12 <= len(digits) <= 19 and _luhn_valid(digits)


_CARD_ISSUERS: tuple[tuple[str, str, frozenset[int]], ...] = (
    # (lowest prefix, highest prefix, valid lengths) — prefixes compared as
    # equal-length digit strings.
    ("4", "4", frozenset({13, 16, 19})),  # Visa
    ("51", "55", frozenset({16})),  # Mastercard
    ("2221", "2720", frozenset({16})),  # Mastercard 2-series
    ("34", "34", frozenset({15})),  # American Express
    ("37", "37", frozenset({15})),  # American Express
    ("6011", "6011", frozenset(range(16, 20))),  # Discover
    ("644", "649", frozenset(range(16, 20))),  # Discover
    ("65", "65", frozenset(range(16, 20))),  # Discover
    ("300", "305", frozenset(range(14, 20))),  # Diners Club
    ("36", "36", frozenset(range(14, 20))),  # Diners Club
    ("38", "39", frozenset(range(14, 20))),  # Diners Club
    ("3528", "3589", frozenset(range(16, 20))),  # JCB
    ("62", "62", frozenset(range(16, 20))),  # UnionPay
    ("50", "50", frozenset(range(12, 20))),  # Maestro
    ("56", "69", frozenset(range(12, 20))),  # Maestro
    ("2200", "2204", frozenset(range(16, 20))),  # Mir
    ("60", "60", frozenset({16})),  # RuPay
    ("81", "82", frozenset({16})),  # RuPay
    ("508", "508", frozenset({16})),  # RuPay
    ("1", "1", frozenset({15})),  # UATP
)


def card_issuer(value: str) -> bool:
    """Whether the number starts with a card network's prefix and has its length.

    Luhn alone passes one digit string in ten, so on its own it confirms far
    more than card numbers: a PDF creation date, `D:20260909103836`, is fourteen
    digits that satisfy it. Every card network assigns numbers from published
    prefix ranges at fixed lengths, and a timestamp or an order number almost
    never falls inside one, so the two checks together are what a confirmed
    card number means.
    """
    digits = _digits(value)
    for low, high, lengths in _CARD_ISSUERS:
        prefix = digits[: len(low)]
        if len(prefix) == len(low) and low <= prefix <= high and len(digits) in lengths:
            return True
    return False


_CARD_GROUPS = frozenset({(4, 4, 4, 4), (4, 6, 5), (4, 6, 4), (4, 4, 4, 4, 3), (4, 4, 4, 1)})
"""How a card number is written when it is broken up: Visa and Mastercard, American Express,
Diners Club, and the 19 and 13 digit numbers some issuers use."""


def card_grouping(value: str) -> bool:
    """Whether the digits are written as a card number is: unbroken, or in a card's groups.

    Luhn passes one digit string in ten and issuer prefixes are wide, so the figures of a
    table row, read left to right, pass both now and then: `1,909 2,825 -916` in a list of
    subsidiaries came out as a confirmed card. No card is printed in groups of three.
    """
    groups = tuple(len(part) for part in re.split(r"[ -]", value.strip()) if part)
    # OCR spaces a card number oddly, `4 111 1111 1111 1111`, but still leaves its fours.
    return len(groups) == 1 or groups in _CARD_GROUPS or groups.count(4) >= 3


# ISO 13616 lengths for the countries whose IBANs these documents most often carry.
# A country not listed is checked by mod-97 and the general length range alone.
_IBAN_LENGTHS = {
    "AD": 24, "AE": 23, "AT": 20, "BE": 16, "BG": 22, "BR": 29, "CH": 21, "CY": 28,
    "CZ": 24, "DE": 22, "DK": 18, "EE": 20, "ES": 24, "FI": 18, "FR": 27, "GB": 22,
    "GI": 23, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21,
    "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28,
    "PT": 25, "RO": 24, "SA": 24, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "TR": 26,
}  # fmt: skip


# The SWIFT IBAN registry, and the countries of Africa that use IBANs outside it.
_IBAN_COUNTRIES = frozenset({
    "AD", "AE", "AL", "AT", "AZ", "BA", "BE", "BG", "BH", "BI", "BR", "BY", "CH", "CR", "CY",
    "CZ", "DE", "DJ", "DK", "DO", "EE", "EG", "ES", "FI", "FK", "FO", "FR", "GB", "GE", "GI",
    "GL", "GR", "GT", "HN", "HR", "HU", "IE", "IL", "IQ", "IS", "IT", "JO", "KW", "KZ", "LB",
    "LC", "LI", "LT", "LU", "LV", "LY", "MC", "MD", "ME", "MK", "MN", "MR", "MT", "MU", "NI",
    "NL", "NO", "OM", "PK", "PL", "PS", "PT", "QA", "RO", "RS", "RU", "SA", "SC", "SD", "SE",
    "SI", "SK", "SM", "SO", "ST", "SV", "TL", "TN", "TR", "UA", "VA", "VG", "XK", "YE", "AO",
    "BF", "BJ", "CF", "CG", "CI", "CM", "CV", "DZ", "GA", "GQ", "GW", "IR", "KM", "MA", "MG",
    "ML", "MZ", "NE", "SN", "TD", "TG",
})  # fmt: skip


def iban_mod97(value: str) -> bool:
    """ISO 13616: move the first four characters to the end, then mod 97 must be 1."""
    cleaned = "".join(value.split()).upper()
    if not 15 <= len(cleaned) <= 34 or not cleaned[:2].isalpha() or not cleaned[2:4].isdigit():
        return False
    # Only the countries that issue IBANs: `RB354XW76J3RW5052`, a code in a US patient list,
    # passed mod-97 with a country that does not exist.
    if cleaned[:2] not in _IBAN_COUNTRIES:
        return False
    # Each country's IBAN has one length. Without it, a Portuguese CPE code and the word
    # after it pass mod-97 about once in 97 tries.
    expected = _IBAN_LENGTHS.get(cleaned[:2])
    if expected is not None and len(cleaned) != expected:
        return False
    rearranged = cleaned[4:] + cleaned[:4]
    converted = ""
    for char in rearranged:
        if char.isdigit():
            converted += char
        elif char.isalpha():
            converted += str(ord(char) - 55)
        else:
            return False
    try:
        return int(converted) % 97 == 1
    except ValueError:
        return False


def ni_prefix(value: str) -> bool:
    cleaned = "".join(value.split()).upper()
    if len(cleaned) < 2:
        return False
    first, second = cleaned[0], cleaned[1]
    if first in _NI_INVALID_FIRST or second in _NI_INVALID_SECOND:
        return False
    return cleaned[:2] not in _NI_RESERVED_PAIRS


def vat_mod97(value: str) -> bool:
    """UK VAT: both the original mod-97 rule and the later 9755 variant are accepted."""
    digits = _digits(value)
    if len(digits) not in (9, 12):
        return False
    body, check = digits[:7], int(digits[7:9])
    weighted = sum(int(d) * w for d, w in zip(body, (8, 7, 6, 5, 4, 3, 2), strict=True))
    return (weighted + check) % 97 == 0 or (weighted + 55 + check) % 97 == 0


def sort_code(value: str) -> bool:
    digits = _digits(value)
    # Six digits, and not an obviously fake run like 000000 or 111111.
    return len(digits) == 6 and len(set(digits)) > 1


def uk_postcode(value: str) -> bool:
    return bool(_UK_POSTCODE.match(value.strip()))


def uk_phone(value: str) -> bool:
    cleaned = "".join(value.split()).replace("-", "")
    if cleaned.startswith("+44"):
        cleaned = "0" + cleaned[3:]
    digits = _digits(cleaned)
    if len(digits) not in (10, 11):
        return False
    return digits.startswith(_VALID_UK_PHONE_PREFIXES)


def plausible_dob(value: str) -> bool:
    """A date that could belong to a living person."""
    today = dt.date.today()
    candidates = (
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%d/%m/%y",
        "%d %b %Y",
        "%d %B %Y",
        "%Y-%m-%d",
    )
    text = " ".join(value.split())
    # OCR drops the spaces of a written date: 14March1981.
    text = re.sub(r"(?<=\d)(?=[^\W\d_])|(?<=[^\W\d_])(?=\d)", " ", text)
    for fmt in candidates:
        try:
            parsed = dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
        age = (today - parsed).days / 365.25
        return 0 <= age <= 120
    return False


# --- other jurisdictions ---------------------------------------------------


def _weighted_mod(digits: str, weights: tuple[int, ...], modulus: int) -> int:
    return sum(int(d) * w for d, w in zip(digits, weights, strict=True)) % modulus


def us_ssn(value: str) -> bool:
    """US Social Security number, by the SSA's published exclusions.

    A record that shows only the last four digits, `xxx-xx-1660`, still carries them, and
    HIPAA counts any part of the number as an identifier.
    """
    masked = re.fullmatch(r"[xX*•#]{3}-[xX*•#]{2}-(\d{4})", value.strip())
    if masked:
        return masked.group(1) != "0000"
    digits = _digits(value)
    if len(digits) != 9:
        return False
    area, group, serial = digits[:3], digits[3:5], digits[5:]
    if area in {"000", "666"} or area.startswith("9"):
        return False
    return group != "00" and serial != "0000"


def ipv4(value: str) -> bool:
    """Four numbers from 0 to 255, none written with a leading zero."""
    parts = value.split(".")
    return len(parts) == 4 and all(
        part.isdigit() and int(part) <= 255 and (part == "0" or not part.startswith("0"))
        for part in parts
    )


def us_ein(value: str) -> bool:
    digits = _digits(value)
    # Only the shape and a valid campus prefix; the EIN carries no checksum.
    return len(digits) == 9 and digits[:2] not in {"00", "07", "08", "09", "17", "18", "19"}


def aba_routing(value: str) -> bool:
    """US bank routing number, ABA checksum."""
    digits = _digits(value)
    if len(digits) != 9:
        return False
    return _weighted_mod(digits, (3, 7, 1, 3, 7, 1, 3, 7, 1), 10) == 0


def nl_bsn(value: str) -> bool:
    """Dutch citizen number, the eleven-proof."""
    digits = _digits(value)
    if len(digits) != 9 or digits == "0" * 9:
        return False
    total = sum(int(d) * w for d, w in zip(digits, (9, 8, 7, 6, 5, 4, 3, 2, -1), strict=True))
    return total % 11 == 0


_PT_NIF_PREFIXES = ("45", "70", "71", "72", "74", "75", "77", "78", "79")


def pt_nif(value: str) -> bool:
    """Portuguese tax number, mod-11 check digit."""
    digits = _digits(value)
    # People: 1, 2 and, since the 2s ran out, 3; 45 for non-residents. Companies and other
    # entities: 5, 6, 8, 9 and the 7s (estates, funds, non-resident bodies).
    if len(digits) != 9 or not (digits[0] in "1235689" or digits[:2] in _PT_NIF_PREFIXES):
        return False
    total = sum(int(d) * (9 - i) for i, d in enumerate(digits[:8]))
    check = 11 - (total % 11)
    return int(digits[8]) == (0 if check >= 10 else check)


_ES_DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"
_ES_NIE_PREFIX = {"X": "0", "Y": "1", "Z": "2"}
_ES_CIF_CONTROL_LETTERS = "JABCDEFGHI"
_ES_CIF_DIGIT_PREFIXES = frozenset("ABEH")
_ES_CIF_LETTER_PREFIXES = frozenset("NPQRSW")
_ES_CIF_EITHER_PREFIXES = frozenset("CDFGJUV")


def es_dni(value: str) -> bool:
    """Spanish DNI or NIE, letter derived from the number mod 23."""
    cleaned = "".join(value.split()).upper().replace("-", "")
    if len(cleaned) != 9:
        return False
    body, letter = cleaned[:8], cleaned[8]
    if body[0] in _ES_NIE_PREFIX:
        body = _ES_NIE_PREFIX[body[0]] + body[1:]
    if not body.isdigit() or not letter.isalpha():
        return False
    return _ES_DNI_LETTERS[int(body) % 23] == letter


def es_nie(value: str) -> bool:
    """Spanish NIE: leading X/Y/Z mapped to 0/1/2, seven digits, mod-23 check letter."""
    cleaned = "".join(value.split()).upper().replace("-", "")
    if len(cleaned) != 9 or cleaned[0] not in _ES_NIE_PREFIX:
        return False
    body, letter = _ES_NIE_PREFIX[cleaned[0]] + cleaned[1:8], cleaned[8]
    if not body.isdigit() or not letter.isalpha():
        return False
    return _ES_DNI_LETTERS[int(body) % 23] == letter


def es_cif(value: str) -> bool:
    """Spanish CIF: entity prefix letter, seven digits, and control digit or letter."""
    cleaned = "".join(value.split()).upper().replace("-", "")
    if len(cleaned) != 9:
        return False
    prefix, digits, control = cleaned[0], cleaned[1:8], cleaned[8]
    if not digits.isdigit():
        return False
    even_sum = sum(int(digits[i]) for i in (1, 3, 5))
    odd_sum = sum((p := int(digits[i]) * 2) // 10 + p % 10 for i in (0, 2, 4, 6))
    check = (10 - (even_sum + odd_sum) % 10) % 10
    expected_digit = str(check)
    expected_letter = _ES_CIF_CONTROL_LETTERS[check]
    if prefix in _ES_CIF_LETTER_PREFIXES:
        return control == expected_letter
    if prefix in _ES_CIF_DIGIT_PREFIXES:
        return control == expected_digit
    if prefix in _ES_CIF_EITHER_PREFIXES:
        return control in (expected_digit, expected_letter)
    return False


def ie_pps(value: str) -> bool:
    """Irish PPS number: seven digits, a check letter, optionally a second letter."""
    cleaned = "".join(value.split()).upper()
    if len(cleaned) not in (8, 9) or not cleaned[:7].isdigit():
        return False
    total = sum(int(d) * (8 - i) for i, d in enumerate(cleaned[:7]))
    if len(cleaned) == 9 and cleaned[8].isalpha():
        total += (ord(cleaned[8]) - 64) * 9
    return "WABCDEFGHIJKLMNOPQRSTUV"[total % 23] == cleaned[7]


_NIR_GROUPS = frozenset({(15,), (13, 2), (1, 2, 2, 2, 3, 3, 2), (1, 2, 2, 5, 3, 2)})
"""How a NIR is written: unbroken, with its key apart, or in the groups of the carte Vitale."""


def fr_nir(value: str) -> bool:
    """French social security number, mod-97 check on the first thirteen digits.

    The key passes one number in 97, so two numbers side by side in a table, an eleven-digit
    member ID and a ZIP code (`10496103777 86797`), now and then pass it. A NIR is not
    broken up that way.
    """
    groups = tuple(len(part) for part in value.split())
    if groups not in _NIR_GROUPS:
        return False
    cleaned = "".join(value.split()).upper()
    body = cleaned[:13].replace("2A", "19").replace("2B", "18")
    check = cleaned[13:15]
    if not body.isdigit() or not check.isdigit():
        return False
    return int(check) == 97 - (int(body) % 97)


def fr_siren(value: str) -> bool:
    """French SIREN company number: nine digits with a Luhn check digit."""
    digits = _digits(value)
    return len(digits) == 9 and digits != "0" * 9 and _luhn_valid(digits)


def fr_siret(value: str) -> bool:
    """French SIRET establishment number: 9-digit SIREN and 5-digit NIC.

    Standard SIRET numbers pass Luhn across all 14 digits. Secondary
    establishments of La Poste (SIREN 356000000, except head office
    35600000000048) instead require the digit sum to be divisible by 5.
    """
    digits = _digits(value)
    if len(digits) != 14 or not fr_siren(digits[:9]):
        return False
    if digits.startswith("356000000") and digits != "35600000000048":
        return sum(int(d) for d in digits) % 5 == 0
    return _luhn_valid(digits)


def de_steuer_id(value: str) -> bool:
    """German tax identification number: eleven digits, ISO 7064 check digit."""
    digits = _digits(value)
    if len(digits) != 11:
        return False
    # Exactly one digit repeats in the first ten, which is what distinguishes a
    # real Steuer-ID from an arbitrary eleven-digit run.
    counts = {d: digits[:10].count(d) for d in set(digits[:10])}
    if sorted(counts.values(), reverse=True)[0] not in (2, 3):
        return False
    product = 10
    for digit in digits[:10]:
        total = (int(digit) + product) % 10 or 10
        product = (2 * total) % 11
    check = (11 - product) % 10
    return check == int(digits[10])


_EU_VAT_BODIES = {
    "AT": r"U\d{8}",
    "BE": r"[01]\d{9}",
    "BG": r"\d{9,10}",
    "CY": r"\d{8}[A-Z]",
    "CZ": r"\d{8,10}",
    "DE": r"\d{9}",
    "DK": r"\d{8}",
    "EE": r"\d{9}",
    "EL": r"\d{9}",
    "ES": r"[A-Z0-9]\d{7}[A-Z0-9]",
    "FI": r"\d{8}",
    "FR": r"[A-HJ-NP-Z0-9]{2}\d{9}",
    "HR": r"\d{11}",
    "HU": r"\d{8}",
    "IE": r"\d{7}[A-Z]{1,2}|\d[A-Z+*]\d{5}[A-Z]",
    "IT": r"\d{11}",
    "LT": r"\d{9}|\d{12}",
    "LU": r"\d{8}",
    "LV": r"\d{11}",
    "MT": r"\d{8}",
    "NL": r"\d{9}B\d{2}",
    "PL": r"\d{10}",
    "PT": r"\d{9}",
    "RO": r"\d{2,10}",
    "SE": r"\d{12}",
    "SI": r"\d{8}",
    "SK": r"\d{10}",
}
"""What follows the country code in each member state's VAT number, as VIES lists them."""


def eu_vat(value: str) -> bool:
    """Any EU or UK VAT number, by its country's own shape.

    The country code has to be written in capitals, as a VAT number is: patterns match without
    regard to case, and a word that starts with two letters of a country code is not one. A
    reader of research papers found `benchmark163` reported as a Belgian number, when length
    was all that was checked.
    """
    written = "".join(value.split()).replace("-", "")
    if len(written) < 4 or not written[:2].isalpha() or not written[:2].isupper():
        return False
    country, body = written[:2], written[2:].upper()
    if country == "GB":
        return len(body) in (9, 12) and vat_mod97(body)
    shape = _EU_VAT_BODIES.get(country)
    return shape is not None and re.fullmatch(shape, body) is not None


def _plausible_date(day: int, month: int) -> bool:
    return 1 <= month <= 12 and 1 <= day <= 31


_TWO_DIGIT_COUNTRY_CODES = frozenset(
    [
        "20",
        "27",
        "30",
        "31",
        "32",
        "33",
        "34",
        "36",
        "39",
        "40",
        "41",
        "43",
        "44",
        "45",
        "46",
        "47",
        "48",
        "49",
        "51",
        "52",
        "53",
        "54",
        "55",
        "56",
        "57",
        "58",
        "60",
        "61",
        "62",
        "63",
        "64",
        "65",
        "66",
        "81",
        "82",
        "84",
        "86",
        "90",
        "91",
        "92",
        "93",
        "94",
        "95",
        "98",
    ]
)
"""The ITU country calling codes that are two digits long. One and seven stand alone, and
every other code is three digits."""


def _country_code_is_whole(value: str) -> bool:
    """Whether the digits before the first separator can be a country calling code.

    A number is never written with a separator inside its country code. `+3.33) 0.74 17.34`,
    out of a table of score changes, starts with `+3`, which is no country's code.
    """
    lead = re.match(r"\+(\d+)", value.strip())
    if lead is None:
        return False
    first = lead.group(1)
    if len(first) > 3:
        return True  # written without a separator after the code, which cannot be checked
    if len(first) == 1:
        return first in "17"
    if len(first) == 2:
        return first in _TWO_DIGIT_COUNTRY_CODES
    return first[0] not in "17" and first[:2] not in _TWO_DIGIT_COUNTRY_CODES


def e164_phone(value: str) -> bool:
    """An international number with a country code, other than +44, of 8 to 15 digits."""
    digits = _digits(value)
    return (
        value.strip().startswith("+")
        and 8 <= len(digits) <= 15
        and not digits.startswith("44")
        and _country_code_is_whole(value)
    )


def nanp_phone(value: str) -> bool:
    """A North American number: area code and exchange each start with 2 to 9."""
    digits = _digits(value)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return len(digits) == 10 and digits[0] in "23456789" and digits[3] in "23456789"


_CF_ODD = dict(zip("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    [1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20,
     11, 3, 6, 8, 12, 14, 16, 10, 22, 25, 24, 23], strict=True))  # fmt: skip


def it_codice_fiscale(value: str) -> bool:
    """Italian tax code: sixteen characters, check letter from odd and even position tables."""
    code = "".join(value.split()).upper()
    if len(code) != 16 or not code.isalnum():
        return False
    total = 0
    for position, char in enumerate(code[:15]):
        if position % 2 == 0:
            total += _CF_ODD[char]
        else:
            total += int(char) if char.isdigit() else ord(char) - 65
    return chr(total % 26 + 65) == code[15]


def be_national_number(value: str) -> bool:
    """Belgian national register number: mod-97 check, with a 2 prefix for births from 2000."""
    digits = _digits(value)
    if len(digits) != 11:
        return False
    body, check = digits[:9], int(digits[9:])
    return check in (97 - int(body) % 97, 97 - int("2" + body) % 97)


def pl_pesel(value: str) -> bool:
    """Polish PESEL: weighted mod-10 check digit."""
    digits = _digits(value)
    if len(digits) != 11:
        return False
    total = _weighted_mod(digits[:10], (1, 3, 7, 9, 1, 3, 7, 9, 1, 3), 10)
    return (10 - total) % 10 == int(digits[10])


def se_personnummer(value: str) -> bool:
    """Swedish personal identity number: a date, a serial and a Luhn check digit."""
    digits = _digits(value)
    if len(digits) == 12:
        digits = digits[2:]
    if len(digits) != 10:
        return False
    day = int(digits[4:6])
    # Coordination numbers add 60 to the day.
    return _plausible_date(day - 60 if day > 60 else day, int(digits[2:4])) and _luhn_valid(digits)


def dk_cpr(value: str) -> bool:
    """Danish CPR number: a DDMMYY date and a four-digit serial. It has no checksum."""
    digits = _digits(value)
    return len(digits) == 10 and _plausible_date(int(digits[:2]), int(digits[2:4]))


def no_fnr(value: str) -> bool:
    """Norwegian identity number (fødselsnummer): DDMMYY, three digits, two mod-11 check digits."""
    digits = _digits(value)
    if len(digits) != 11:
        return False
    day = int(digits[:2])
    month = int(digits[2:4])
    # D-numbers add 4 to the first digit of the day (day between 41 and 71).
    # H-numbers add 4 to the first digit of the month (month between 41 and 52).
    if not _plausible_date(day - 40 if day > 40 else day, month - 40 if month > 40 else month):
        return False
    w1 = (3, 7, 6, 1, 8, 9, 4, 5, 2)
    w2 = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
    r1 = sum(int(d) * w for d, w in zip(digits[:9], w1, strict=True)) % 11
    k1 = 0 if r1 == 0 else 11 - r1
    if k1 != int(digits[9]):
        return False
    r2 = sum(int(d) * w for d, w in zip(digits[:10], w2, strict=True)) % 11
    k2 = 0 if r2 == 0 else 11 - r2
    return k2 == int(digits[10])


def fi_hetu(value: str) -> bool:
    """Finnish identity code (henkilötunnus): DDMMYY, century sign, 3 digits, check character."""
    code = value.strip().upper()
    if re.fullmatch(r"\d{6}[+\-A-FU-Y]\d{3}[0-9A-Z]", code) is None:
        return False
    sign = code[6]
    century = 1800 if sign == "+" else 1900 if sign in "-YXWVU" else 2000
    try:
        dt.date(century + int(code[4:6]), int(code[2:4]), int(code[:2]))
    except ValueError:
        return False
    return "0123456789ABCDEFHJKLMNPRSTUVWXY"[int(code[:6] + code[7:10]) % 31] == code[10]


def ch_ahv(value: str) -> bool:
    """Swiss AHV number: 756, then an EAN-13 check digit."""
    digits = _digits(value)
    if len(digits) != 13 or not digits.startswith("756"):
        return False
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits[:12]))
    return (10 - total % 10) % 10 == int(digits[12])


def _mod11_digit(digits: str, weights: range | tuple[int, ...]) -> int:
    remainder = sum(int(d) * w for d, w in zip(digits, weights, strict=True)) % 11
    return 0 if remainder < 2 else 11 - remainder


def br_cpf(value: str) -> bool:
    """Brazilian CPF: two mod-11 check digits."""
    digits = _digits(value)
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    first = _mod11_digit(digits[:9], range(10, 1, -1))
    second = _mod11_digit(digits[:10], range(11, 1, -1))
    return digits[9:] == f"{first}{second}"


def br_cnpj(value: str) -> bool:
    """Brazilian CNPJ: two mod-11 check digits."""
    digits = _digits(value)
    if len(digits) != 14 or len(set(digits)) == 1:
        return False
    first = _mod11_digit(digits[:12], (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    second = _mod11_digit(digits[:13], (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    return digits[12:] == f"{first}{second}"


_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6), (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8), (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2), (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4), (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)  # fmt: skip
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2), (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0), (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5), (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)  # fmt: skip


def verhoeff(value: str) -> bool:
    checksum = 0
    for position, digit in enumerate(reversed(_digits(value))):
        checksum = _VERHOEFF_D[checksum][_VERHOEFF_P[position % 8][int(digit)]]
    return checksum == 0


def in_aadhaar(value: str) -> bool:
    """Indian Aadhaar number: twelve digits, not starting 0 or 1, Verhoeff check digit."""
    digits = _digits(value)
    return len(digits) == 12 and digits[0] not in "01" and verhoeff(digits)


def in_pan(value: str) -> bool:
    """Indian PAN: five letters, four digits, a letter; the fourth letter is the holder type."""
    code = "".join(value.split()).upper()
    return (
        len(code) == 10
        and code[:5].isalpha()
        and code[5:9].isdigit()
        and code[9].isalpha()
        and code[3] in "ABCFGHJLPT"
    )


_BASE36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def in_gstin(value: str) -> bool:
    """Indian GSTIN: a state code, the holder's PAN, an entity digit, Z, a check character.

    The check character is a base-36 Luhn variant over the first fourteen characters.
    """
    code = "".join(value.split()).upper()
    # 97 is "Other Territory", for places outside the numbered states.
    if len(code) != 15 or not code[:2].isdigit() or int(code[:2]) not in (*range(1, 39), 97):
        return False
    if not in_pan(code[2:12]) or code[13] != "Z" or any(c not in _BASE36 for c in code):
        return False
    total = 0
    for position, char in enumerate(code[:14]):
        product = _BASE36.index(char) * (2 if position % 2 else 1)
        total += product // 36 + product % 36
    return _BASE36[(36 - total % 36) % 36] == code[14]


def in_ifsc(value: str) -> bool:
    """Indian IFSC: four letters for the bank, a zero, six characters for the branch."""
    code = "".join(value.split()).upper()
    return len(code) == 11 and code[:4].isalpha() and code[4] == "0" and code[5:].isalnum()


# ISO 3166-1 alpha-2 country codes, grouped by their first letter for readability.
_ISO_COUNTRY_CODES_BY_LETTER: dict[str, str] = {
    "A": "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ",
    "B": "BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ",
    "C": "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ",
    "D": "DE DJ DK DM DO DZ",
    "E": "EC EE EG EH ER ES ET",
    "F": "FI FJ FK FM FO FR",
    "G": "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY",
    "H": "HK HM HN HR HT HU",
    "I": "ID IE IL IM IN IO IQ IR IS IT",
    "J": "JE JM JO JP",
    "K": "KE KG KH KI KM KN KP KR KW KY KZ",
    "L": "LA LB LC LI LK LR LS LT LU LV LY",
    "M": "MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ",
    "N": "NA NC NE NF NG NI NL NO NP NR NU NZ",
    "O": "OM",
    "P": "PA PE PF PG PH PK PL PM PN PR PS PT PW PY",
    "Q": "QA",
    "R": "RE RO RS RU RW",
    "S": "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ",
    "T": "TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ",
    "U": "UA UG UM US UY UZ",
    "V": "VA VC VE VG VI VN VU",
    "W": "WF WS",
    "Y": "YE YT",
    "Z": "ZA ZM ZW",
}
_ISO_COUNTRY_CODES: frozenset[str] = frozenset(
    code for codes in _ISO_COUNTRY_CODES_BY_LETTER.values() for code in codes.split()
)


def bic_swift(value: str) -> bool:
    """ISO 9362 BIC/SWIFT: 4 bank letters, 2 ISO country letters, 2 location, optional 3 branch."""
    code = "".join(value.split())
    if len(code) not in (8, 11) or not code.isascii():
        return False
    if not code.isalnum() or code.upper() != code:
        return False
    if not code[:4].isalpha():
        return False
    return code[4:6] in _ISO_COUNTRY_CODES


def pk_cnic(value: str) -> bool:
    """Pakistani CNIC: thirteen digits, the first naming the province, 1 to 7."""
    digits = _digits(value)
    return len(digits) == 13 and digits[0] in "1234567"


def ca_sin(value: str) -> bool:
    """Canadian Social Insurance Number: nine digits, Luhn, not starting 0 or 8."""
    digits = _digits(value)
    return len(digits) == 9 and digits[0] not in "08" and _luhn_valid(digits)


def au_tfn(value: str) -> bool:
    """Australian Tax File Number: nine digits with a weighted mod-11 check."""
    digits = _digits(value)
    if len(digits) != 9:
        return False
    return _weighted_mod(digits, (1, 4, 3, 7, 5, 8, 6, 9, 10), 11) == 0


def au_abn(value: str) -> bool:
    digits = _digits(value)
    if len(digits) != 11 or digits[0] == "0":
        return False
    adjusted = str(int(digits[0]) - 1) + digits[1:]
    return _weighted_mod(adjusted, (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19), 89) == 0


def au_medicare(value: str) -> bool:
    digits = _digits(value)
    if len(digits) not in (10, 11) or digits[0] not in "23456":
        return False
    if "0" in digits[9:]:
        return False
    return _weighted_mod(digits[:8], (1, 3, 7, 9, 1, 3, 7, 9), 10) == int(digits[8])


def tr_tckn(value: str) -> bool:
    """Turkish citizen number (T.C. Kimlik No): eleven digits, the last two check digits."""
    digits = _digits(value)
    if len(digits) != 11 or digits[0] == "0":
        return False
    d = [int(c) for c in digits]
    tenth = (7 * sum(d[0:9:2]) - sum(d[1:8:2])) % 10
    return d[9] == tenth and d[10] == sum(d[:10]) % 10


def tr_vkn(value: str) -> bool:
    """Turkish tax number (Vergi Kimlik No): ten digits, the last a check digit."""
    digits = _digits(value)
    if len(digits) != 10 or digits == "0" * 10:
        return False
    total = 0
    for i, c in enumerate(digits[:9]):
        shifted = (int(c) + 9 - i) % 10
        total += 9 if shifted == 9 else shifted * 2 ** (9 - i) % 9
    return int(digits[9]) == -total % 10


def jwt_header(value: str) -> bool:
    """A JSON Web Token: its first part decodes to a JSON object that names an `alg`.

    Three runs of base64 joined by dots are common enough in URLs and logs. The header is
    what makes one a token.
    """

    header = value.split(".", 1)[0]
    try:
        decoded = base64.urlsafe_b64decode(header + "=" * (-len(header) % 4))
        parsed = json.loads(decoded)
    except (binascii.Error, ValueError):
        return False
    return isinstance(parsed, dict) and "alg" in parsed


_PLACEHOLDER = re.compile(
    r"(?i)^(?:x+|\*+|\.+|-+|_+|0+|1234\w*|changeme\w*|password\w*|passw(?:or)?d?|secret\w*|"
    r"your[_-]?\w*|my[_-]?\w*|example\w*|sample\w*|dummy\w*|test\w*|placeholder\w*|"
    r"redacted|none|null|undefined|todo|tbd|<[^>]*>|.*example.*|\$\{[^}]*\}|\{\{[^}]*\}\}|%\w+%|\$\w+)$"
)


def real_secret(value: str) -> bool:
    """A value that could be a working secret rather than a placeholder for one.

    Documentation is full of `api_key=your_key_here` and `postgres://user:password@host`.
    A real key mixes letters and digits and does not repeat itself much.
    """

    secret = value.strip("'\"")
    if len(secret) < 8 or _PLACEHOLDER.match(secret):
        return False
    counts = {char: secret.count(char) for char in set(secret)}
    entropy = -sum(n / len(secret) * math.log2(n / len(secret)) for n in counts.values())
    has_digit = any(char.isdigit() for char in secret)
    has_letter = any(char.isalpha() for char in secret)
    return has_digit and has_letter and entropy >= 3.0


VALIDATORS: dict[str, Callable[[str], bool]] = {
    "luhn": luhn,
    "card_issuer": card_issuer,
    "iban_mod97": iban_mod97,
    "ni_prefix": ni_prefix,
    "vat_mod97": vat_mod97,
    "sort_code": sort_code,
    "uk_postcode": uk_postcode,
    "uk_phone": uk_phone,
    "plausible_dob": plausible_dob,
    "us_ssn": us_ssn,
    "us_ein": us_ein,
    "ipv4": ipv4,
    "aba_routing": aba_routing,
    "nl_bsn": nl_bsn,
    "pt_nif": pt_nif,
    "es_dni": es_dni,
    "es_nie": es_nie,
    "es_cif": es_cif,
    "ie_pps": ie_pps,
    "fr_nir": fr_nir,
    "fr_siren": fr_siren,
    "fr_siret": fr_siret,
    "de_steuer_id": de_steuer_id,
    "eu_vat": eu_vat,
    "card_grouping": card_grouping,
    "e164_phone": e164_phone,
    "nanp_phone": nanp_phone,
    "it_codice_fiscale": it_codice_fiscale,
    "be_national_number": be_national_number,
    "pl_pesel": pl_pesel,
    "se_personnummer": se_personnummer,
    "dk_cpr": dk_cpr,
    "no_fnr": no_fnr,
    "fi_hetu": fi_hetu,
    "ch_ahv": ch_ahv,
    "br_cpf": br_cpf,
    "br_cnpj": br_cnpj,
    "in_aadhaar": in_aadhaar,
    "in_pan": in_pan,
    "in_gstin": in_gstin,
    "in_ifsc": in_ifsc,
    "bic_swift": bic_swift,
    "pk_cnic": pk_cnic,
    "ca_sin": ca_sin,
    "au_tfn": au_tfn,
    "au_abn": au_abn,
    "au_medicare": au_medicare,
    "tr_tckn": tr_tckn,
    "tr_vkn": tr_vkn,
    "jwt_header": jwt_header,
    "real_secret": real_secret,
}


def declared(check: CheckConfig, value: str) -> bool:
    """Whether `value` passes a check declared in `sensitive.yaml`."""
    digits = _digits(value)
    if len(digits) not in check.lengths:
        return False
    if check.starts_with and not digits.startswith(tuple(check.starts_with)):
        return False
    if check.method == "luhn":
        return _luhn_valid(digits)
    total = sum(int(d) * w for d, w in zip(digits, check.weights, strict=False))
    remainder = total % check.modulus
    if check.zero:
        return remainder == 0
    result = remainder if check.subtract_from is None else check.subtract_from - remainder
    if result in check.invalid:
        return False
    return check.replace.get(result, result) == int(digits[len(check.weights)])


def validate(
    value: str, names: list[str], checks: Mapping[str, CheckConfig] | None = None
) -> tuple[bool, list[str]]:
    """Run the named validators, written in code or declared in `checks`.

    Returns (all passed, names that passed). An unknown name is skipped.
    """
    passed: list[str] = []
    for name in names:
        checker = VALIDATORS.get(name)
        if checker is not None:
            ok = checker(value)
        elif checks is not None and name in checks:
            ok = declared(checks[name], value)
        else:
            continue
        if not ok:
            return False, passed
        passed.append(name)
    return True, passed
