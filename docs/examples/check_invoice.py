"""Check that an invoice comes back with its IBAN masked and its amount intact."""

import complydoc as cd

IBAN = "GB29 NWBK 6016 1331 9268 19"
AMOUNT = "147,25 EUR"


def check(text: str) -> None:
    """Raise AssertionError unless the IBAN is masked and the amount is still there."""
    identifier = IBAN.replace(" ", "")
    returned = text.replace(" ", "")
    # An empty result has no IBAN in it either, so the amount has to be there too.
    assert AMOUNT in text, "the amount is missing"
    assert identifier not in returned, "the complete IBAN is still there"
    # The last four characters may stay visible. No four in a row of the rest may.
    body = identifier[:-4]
    pieces = [body[i : i + 4] for i in range(len(body) - 3)]
    assert not any(piece in returned for piece in pieces), "part of the IBAN is still there"


def passes(text: str) -> bool:
    try:
        check(text)
    except AssertionError:
        return False
    return True


spaced = f"Total: {AMOUNT}. IBAN: {IBAN}."
compact = f"Total: {AMOUNT}. IBAN: {IBAN.replace(' ', '')}."

# Each case: its label, the text to check, and whether the check should accept it.
cases = [
    ("spaced IBAN", cd.load(spaced).text, True),
    ("compact IBAN", cd.load(compact).text, True),
    ("unchanged spaced input is rejected", spaced, False),
    ("unchanged compact input is rejected", compact, False),
    ("empty output is rejected", "", False),
]

failed = False
for label, text, accepted in cases:
    ok = passes(text) == accepted
    failed = failed or not ok
    print(f"{label}: {'pass' if ok else 'fail'}")

if failed:
    raise SystemExit(1)
