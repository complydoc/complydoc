"""Component 3: find personal and financial identifiers, and report them masked.

The scan reports counts and locations. Values are masked unless `--reveal` was
passed, and categories under `masking.never_reveal` stay masked even then.

Pages with no readable text are recorded by number.
"""

from __future__ import annotations

import logging
import re
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

from complydoc.config.schema import CategoryConfig, SensitiveConfig
from complydoc.fingerprint import identifier_fingerprint
from complydoc.ingest.base import Document
from complydoc.sensitive import review
from complydoc.sensitive.base import (
    DetectorContext,
    Finding,
    SensitiveMatch,
    evidence_of,
)
from complydoc.sensitive.masking import render
from complydoc.sensitive.registry import DetectorUnavailableError, detector_by_id
from complydoc.sensitive.validators import validate
from complydoc.utils.text import line_starts

__all__ = ["ScanResult", "UnscannedCategory", "prepare", "scan", "scan_text"]

# Categories where one run of characters can only be one identifier. Within this
# group overlapping matches are resolved longest-first, so a phone-number pattern
# does not also report the middle of a card number. Categories outside the group
# are independent: a postcode inside a street address is two real findings.
_EXCLUSIVE_GROUP = frozenset(
    {
        "ni_number",
        "sort_code",
        "bank_account_number",
        "in_bank_account",
        "iban",
        "card_number",
        "phone_number",
        "date_of_birth",
        "vat_number",
        "utr",
        "international_phone",
        "us_phone",
        "in_mobile",
        "us_ssn",
        "us_ein",
        "us_routing_number",
        "nl_bsn",
        "pt_nif",
        "pt_niss",
        "pt_civil_id",
        "pt_phone",
        "es_nie",
        "es_cif",
        "de_steuer_id",
        "be_national_number",
        "pl_pesel",
        "se_personnummer",
        "dk_cpr",
        "no_fnr",
        "fi_hetu",
        "fr_nir",
        "fr_siren",
        "fr_siret",
        "ch_ahv",
        "br_cpf",
        "br_cnpj",
        "in_aadhaar",
        "pk_cnic",
        "pk_ntn",
        "ca_sin",
        "au_tfn",
        "au_abn",
        "au_medicare",
        "tr_tckn",
        "tr_vkn",
        "api_key",
        "access_token",
        "password",
    }
)


@dataclass(frozen=True, slots=True)
class Candidate:
    """A validated hit, before overlap resolution and masking."""

    category_id: str
    category: CategoryConfig
    finding: Finding
    validators_passed: list[str]
    by_pattern: bool = False
    """Found by one of the category's patterns, in a category a model reads."""
    by_reviewer: bool = False
    """Added by the configuration's reviewer, which read it with a model of its own."""
    silent: bool = False
    """For covering the text only: a pattern's find in a category whose model could not
    run. Reporting it would put a count on a category that was not scanned."""


@dataclass(frozen=True, slots=True)
class UnscannedCategory:
    category: str
    label: str
    reason: str


@dataclass(slots=True)
class ScanResult:
    path: Path
    matches: list[SensitiveMatch] = field(default_factory=list)
    silent: list[SensitiveMatch] = field(default_factory=list)
    """What the silent categories found: covered wherever the text is masked, and in no
    count, finding or check."""
    unscanned_categories: list[UnscannedCategory] = field(default_factory=list)
    unreadable_pages: list[int] = field(default_factory=list)
    """Pages with no text at all, so nothing could be looked for on them."""
    pages_scanned: int = 0
    reveal_used: bool = False
    reveal_blocked_categories: list[str] = field(default_factory=list)
    models_used: dict[str, str] = field(default_factory=dict)
    """Category to the detector and model that answered for it.

    A category can name several detectors, tried in order, so two runs of the
    same documents can be read by different models. A report that did not say
    which would make those two runs look like the same run.
    """

    @property
    def counts_by_category(self) -> dict[str, int]:
        return dict(Counter(m.category for m in self.matches))

    @property
    def counts_by_severity(self) -> dict[str, int]:
        return dict(Counter(m.severity for m in self.matches))

    @property
    def total(self) -> int:
        return len(self.matches)


def _label_near(text: str, finding: Finding, category: CategoryConfig) -> bool:
    """Whether one of the category's context terms sits beside this match.

    `finding.context_term` is only set for a match that needed a label to be
    reported at all. A match from `patterns` is reported on sight, so it carries
    none even when the label is there, and the tier would otherwise read the
    same for `Sort code: 12-34-56` and a delivery note number.
    """
    if finding.context_term:
        return True
    if not category.context_terms:
        return False
    # The same proximity rule the detector applies, asked a second time.
    from complydoc.sensitive.detectors.regex_detector import _nearby_term

    return (
        _nearby_term(
            text,
            finding.start,
            finding.end,
            tuple(category.context_terms),
            category.context_window_chars,
        )
        is not None
    )


_CONNECTION_USER = re.compile(r"://[^\s:/@]{1,64}:$")


def _in_a_connection_string(text: str, start: int) -> bool:
    """Whether an email-shaped match is the `password@host` of `scheme://user:password@host`.

    That is a password, reported as one, and no one's email address.
    """
    return _CONNECTION_USER.search(text, max(0, start - 90), start) is not None


# A value written after the label of another kind of field is that field, whatever its
# digits happen to satisfy: `Encomenda: 0209396017` is an order number, not a UK phone
# number, and `Tel.: 222880546` is a phone number, not a NIF. Matched against the words
# just before the value on its own line.
_OTHER_FIELD = re.compile(
    r"(?i)\b(?:invoice|fatura|factura|facture|rechnung|fattura|factuur|order|encomenda|"
    r"requisi[çc][ãa]o|pedido|commande|bestell\w*|auftrag|ordine|bestelnummer|purchase order|po|"
    r"ean|gtin|isbn|imei|serial|s[ée]rie|serien\w*|matricola|lote?|lotto|batch|charge|partij|"
    r"tracking|policy|ap[óo]lice|polizza|ticket|ref(?:er[êe]ncia|erence|erenz|erentie|erencia|"
    r"érence)?\.?|kenmerk|vorgang|customer no|account ref|kundennummer|klantnummer|"
    r"delivery note|guia(?: de remessa)?|lieferschein|job(?: number)?|licen[cs]e|"
    r"meter|cpe|hs code|cae|build|version|commit|entidade|atcud|"
    r"tel(?:efone|efon|efoon|[ée]phone|efono)?\.?|phone|mobile?|telem[óo]vel|m[óo]vil|portable|"
    r"cellulare|fax)\b[^\n:]{0,20}[:#]?[ \t]*$"
)
_PHONE_WORDS = re.compile(
    r"(?i)\b(?:tel|phone|mobile|telefone|telem[óo]vel|tel[ée]fono|m[óo]vil|t[ée]l[ée]phone|"
    r"portable|telefon|mobil|telefoon|mobiel|cellulare|telefono|contacto?|fax|call)\b"
)
_CARD_WORDS = re.compile(
    r"(?i)\b(?:card|cart[ãa]o|tarjeta|carte|karte|visa|mastercard|amex|pan)(?:\b|(?=\d|num|no\b|no\.?\d))"
)
# OCR runs the word before into the label and the label into the number, `tocard4111...`:
# a card word right against the digits still names them.
_GLUED_CARD_WORD = re.compile(
    r"(?i)(?:card|cart[ãa]o|tarjeta|carte|karte)(?:[ ]?(?:number|no\.?))?[ \t]*(?:[:#][ \t]*)?$"
)
# On an Indian invoice "PAN" is the Permanent Account Number, a tax identifier, not a
# card's primary account number: `PAN: AAPFU0939F` names no card. OCR runs a whole
# invoice onto one line, so without this every account number that passes Luhn on it
# was reported as a card.
_IN_PAN_LABEL = re.compile(
    r"(?i)\bpan\b(?:[ \t]*(?:no|number|#)\.?)?[ \t]*(?:[:#-][ \t]*)?"
    r"(?-i:[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z])\b"
)
_PHONES = frozenset({"phone_number", "international_phone", "us_phone", "in_mobile", "pt_phone"})


def _another_fields_value(text: str, start: int, end: int, category_id: str) -> bool:
    """Whether a pattern's match is better read as some other field's value.

    Values whose shape is evidence enough stay: an IBAN, an email address, a GSTIN (its
    PAN and check character are), and a card
    number written in a card's groups. A card number in an invoice-number field is still
    a card number.
    """
    value = text[start:end]
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line = text[line_start : len(text) if line_end < 0 else line_end]
    before = text[line_start:start]
    beside_a_card_word = bool(
        _CARD_WORDS.search(_IN_PAN_LABEL.sub(" ", line)) or _GLUED_CARD_WORD.search(before)
    )
    if category_id == "card_number" and value.isdigit() and not beside_a_card_word:
        # Thirteen to nineteen digits in a row pass Luhn one time in ten: an IMEI, an
        # EAN-13 barcode, a serial number. Unbroken, it is a card only beside a card word.
        return True
    if category_id == "in_bank_account" and beside_a_card_word and validate(value, ["luhn"])[0]:
        # "Visa card account number 4111111111111111" is a card, not a bank account.
        return True
    if (
        category_id == "phone_number"
        and re.fullmatch(r"0\d{9,10}", value)
        and not _PHONE_WORDS.search(line)
    ):
        # Ten or eleven digits from a 0, unspaced, are a UK number in shape only: so is
        # half the order, policy and tracking numbers in a folder.
        return True
    if category_id in ("iban", "email_address", "in_gstin") or (
        category_id == "card_number" and not value.isdigit()
    ):
        return False
    label = _OTHER_FIELD.search(before)
    if label is None:
        return False
    # A phone number after a phone label is where it belongs.
    return not (category_id in _PHONES and _PHONE_WORDS.search(label.group(0)))


def _locate(starts: list[int], offset: int) -> tuple[int, int]:
    """(1-indexed line, 0-indexed column) for a character offset."""
    line_index = bisect_right(starts, offset) - 1
    return line_index + 1, offset - starts[line_index]


# Labelled catch-alls, taken only where no identifier of the exclusive group was found:
# "card account number 4111 1111 1111 1111" is a card, and an Indian or UK account
# number beside its label is already reported in its own category.
_FALLBACK_GROUP = frozenset({"account_number"})


def _resolve_overlaps(
    candidates: list[Candidate],
) -> list[Candidate]:
    """Drop overlapping hits within the mutually exclusive identifier group."""
    exclusive = [c for c in candidates if c.category_id in _EXCLUSIVE_GROUP]
    fallback = [c for c in candidates if c.category_id in _FALLBACK_GROUP]
    independent = [
        c
        for c in candidates
        if c.category_id not in _EXCLUSIVE_GROUP and c.category_id not in _FALLBACK_GROUP
    ]

    # Longest first, so a full card number beats a phone-shaped slice of it. At equal
    # length, a match reported beside its own label wins: "CPR-nummer: 010190-1234"
    # is a Danish CPR number, although the digits also fit a UK phone number.
    exclusive.sort(
        key=lambda c: (
            c.finding.end - c.finding.start,
            c.finding.context_term is not None,
            c.finding.confidence or 0.0,
        ),
        reverse=True,
    )
    accepted: list[Candidate] = []
    taken: list[tuple[int, int]] = []
    for candidate in exclusive:
        span = (candidate.finding.start, candidate.finding.end)
        if any(span[0] < end and start < span[1] for start, end in taken):
            continue
        taken.append(span)
        accepted.append(candidate)
    for candidate in fallback:
        span = (candidate.finding.start, candidate.finding.end)
        if not any(span[0] < end and start < span[1] for start, end in taken):
            accepted.append(candidate)

    return accepted + independent


def _reviewed(text: str, candidates: list[Candidate], config: SensitiveConfig) -> list[Candidate]:
    """The candidates the configuration's reviewer keeps, with its scores, and those it adds.

    Silent finds are not shown to it: they only cover the text. A reviewer that fails leaves
    the page as the detectors found it.
    """
    assert config.review is not None
    shown = [c for c in candidates if not (c.silent or c.category.silent)]
    by_span = {(c.finding.start, c.finding.end, c.category_id): c for c in shown}
    found = [
        review.Reviewed(
            c.finding.start,
            c.finding.end,
            c.category_id,
            c.finding.confidence,
            evidence_of(
                c.category.model_backed and not c.by_pattern,
                c.validators_passed,
                c.finding.context_term,
                _label_near(text, c.finding, c.category),
            ),
            c.finding.context_term,
        )
        for c in shown
    ]
    try:
        kept = review.load(config.review)(text, found)
    except Exception as failure:
        review.said(config.review, failure)
        return candidates

    out = [c for c in candidates if c.silent or c.category.silent]
    for item in kept:
        category = config.categories.get(item.category)
        if category is None or not 0 <= item.start < item.end <= len(text):
            continue
        old = by_span.get((item.start, item.end, item.category))
        if old is not None:
            finding = replace(old.finding, confidence=item.confidence)
            out.append(replace(old, finding=finding))
        else:
            finding = Finding(item.start, item.end, item.confidence, item.context_term)
            out.append(Candidate(item.category, category, finding, [], by_reviewer=True))
    return out


def _run_detector_chain(
    category_id: str,
    category: CategoryConfig,
    text: str,
    models_used: dict[str, str] | None,
) -> tuple[list[Finding] | None, CategoryConfig, str]:
    """Try each detector link in `category.chain()`; return findings, effective link, and reason."""
    reason = f"no detector named {category.detector!r} is registered"
    for detector_id, link in category.chain():
        engine = detector_by_id(detector_id)
        if engine is None:
            reason = f"no detector named {detector_id!r} is registered"
            continue
        try:
            findings = engine.find(text, DetectorContext(category_id, link))
        except DetectorUnavailableError as exc:
            reason = str(exc)
            continue
        # Detectors include registered plugins and model code. One that fails
        # leaves its category unscanned, and the report says so.
        except Exception as exc:
            reason = f"{type(exc).__name__}: {exc}"
            continue
        if models_used is not None and link.model_backed:
            model = link.model.name if link.model is not None else detector_id
            models_used[category_id] = f"{detector_id}: {model}"
        return findings, link, ""
    return None, category, reason


def _pattern_candidates(
    category_id: str,
    category: CategoryConfig,
    text: str,
    findings: list[Finding] | None,
    config: SensitiveConfig,
) -> list[Candidate]:
    """Extra regex matches for model-backed categories that also carry patterns."""
    if category.detector == "regex" or not category.patterns:
        return []
    rules = detector_by_id("regex")
    if rules is None:
        return []
    found_by_model = findings or []
    # What the model's reading will keep: a find under the category's threshold is dropped
    # later. A rule's find beside its own label ("DRAW: Somchai P.") is kept over one of
    # those, and over a model's find it reaches past, so a name is masked whole.
    kept_by_model = [
        f for f in found_by_model if f.confidence is None or f.confidence >= category.min_confidence
    ]
    result: list[Candidate] = []
    for finding in rules.find(text, DetectorContext(category_id, category)):
        if finding.context_term is not None:
            shadowed = any(f.start <= finding.start and finding.end <= f.end for f in kept_by_model)
        else:
            shadowed = any(finding.start < f.end and f.start < finding.end for f in found_by_model)
        if shadowed:
            continue
        value = text[finding.start : finding.end]
        passed, names = validate(value, category.validators, config.checks)
        if passed:
            result.append(
                Candidate(
                    category_id,
                    category,
                    finding,
                    names,
                    by_pattern=True,
                    # With no model's reading to add to, a rule's finds alone would
                    # read as the category's count: they cover the text, and no more.
                    silent=findings is None,
                )
            )
    return result


def _filter_findings(
    category_id: str,
    category: CategoryConfig,
    text: str,
    findings: list[Finding],
    config: SensitiveConfig,
) -> list[Candidate]:
    """Validate and filter raw detector findings into candidates for overlap resolution."""
    accepted: list[Candidate] = []
    for finding in findings:
        # A detector with no score of its own cannot be filtered on one.
        # It is labelled instead, by its evidence tier.
        if finding.confidence is not None and finding.confidence < category.min_confidence:
            continue
        value = text[finding.start : finding.end]
        passed, names = validate(value, category.validators, config.checks)
        if not passed:
            continue
        if category_id == "email_address" and _in_a_connection_string(text, finding.start):
            continue
        # Only the identifiers that rest on a shape and a checksum: a pattern of the
        # caller's own, such as a concept, means what it says wherever it is.
        if (
            category.detector == "regex"
            and (category_id in _EXCLUSIVE_GROUP or category.validators)
            and _another_fields_value(text, finding.start, finding.end, category_id)
        ):
            continue
        accepted.append(Candidate(category_id, category, finding, names))
    return accepted


def _scan_page(
    page_number: int,
    text: str,
    config: SensitiveConfig,
    reveal: bool,
    unavailable: dict[str, str],
    models_used: dict[str, str] | None = None,
    silent: list[SensitiveMatch] | None = None,
) -> list[SensitiveMatch]:
    """The page's matches. What its silent categories found goes to `silent`, when given."""
    candidates: list[Candidate] = []

    for category_id, category in config.enabled_categories.items():
        if category_id in unavailable:
            continue
        findings, effective, reason = _run_detector_chain(category_id, category, text, models_used)
        candidates.extend(_pattern_candidates(category_id, category, text, findings, config))
        if findings is None:
            unavailable[category_id] = reason
            continue
        candidates.extend(_filter_findings(category_id, effective, text, findings, config))

    if config.review:
        candidates = _reviewed(text, candidates, config)

    # What is reported is settled among the reported categories alone, as if the silent
    # ones were not there; a silent find is kept only where nothing reported covers it.
    def is_silent(c: Candidate) -> bool:
        return c.silent or c.category.silent

    reported = _resolve_overlaps([c for c in candidates if not is_silent(c)])
    taken = [(c.finding.start, c.finding.end) for c in reported]
    quiet = [
        c
        for c in _resolve_overlaps([c for c in candidates if is_silent(c)])
        if not any(c.finding.start < end and start < c.finding.end for start, end in taken)
    ]
    starts = line_starts(text)
    matches = _matches(reported, page_number, text, starts, config, reveal)
    if silent is not None:
        silent.extend(_matches(quiet, page_number, text, starts, config, reveal))
    return matches


def _matches(
    candidates: list[Candidate],
    page_number: int,
    text: str,
    starts: list[int],
    config: SensitiveConfig,
    reveal: bool,
) -> list[SensitiveMatch]:
    matches: list[SensitiveMatch] = []
    # A second detector may label part of a protected value as an ordinary email.
    protected = (
        [c.finding for c in candidates if c.category_id in config.masking.never_reveal]
        if reveal
        else []
    )
    for candidate in candidates:
        finding = candidate.finding
        value = text[finding.start : finding.end]
        show = reveal and not any(
            finding.start < other.end and other.start < finding.end for other in protected
        )
        masked, revealed = render(value, candidate.category_id, config.masking, show)
        line, column = _locate(starts, finding.start)
        matches.append(
            SensitiveMatch(
                category=candidate.category_id,
                label=candidate.category.label,
                severity=candidate.category.severity,
                page=page_number,
                line=line,
                column=column,
                length=len(value),
                masked=masked,
                revealed=revealed,
                confidence=finding.confidence,
                evidence=evidence_of(
                    candidate.by_reviewer
                    or (candidate.category.model_backed and not candidate.by_pattern),
                    candidate.validators_passed,
                    finding.context_term,
                    _label_near(text, finding, candidate.category),
                ),
                validators_passed=candidate.validators_passed,
                context_term=finding.context_term,
                fingerprint=identifier_fingerprint(candidate.category_id, value),
            )
        )

    matches.sort(key=lambda m: (m.page, m.line, m.column))
    return matches


def scan_text(
    text: str, config: SensitiveConfig, reveal: bool = False, *, masking: bool = False
) -> tuple[list[SensitiveMatch], dict[str, str]]:
    """Scan a piece of text that is not a page, such as a metadata value.

    With `masking`, what the silent categories found is returned too: the matches are
    for covering the text, not for reporting.

    Returns the matches — located as line and column within `text`, on page 1 —
    and the categories that could not run, with why. Same detectors, same
    validators and the same masking as a page scan, so a finding in metadata is
    judged exactly as it would be in the body of the document.
    """
    matches, silent, unavailable = scan_text_parts(text, config, reveal)
    if masking:
        matches = masking_matches(matches, silent)
    return matches, unavailable


def masking_matches(
    matches: list[SensitiveMatch], silent: list[SensitiveMatch]
) -> list[SensitiveMatch]:
    """Include silent findings only when covering the text."""
    return sorted([*matches, *silent], key=lambda m: (m.page, m.line, m.column))


def scan_text_parts(
    text: str, config: SensitiveConfig, reveal: bool = False
) -> tuple[list[SensitiveMatch], list[SensitiveMatch], dict[str, str]]:
    """Get reportable and mask-only matches from the same detector pass."""
    unavailable: dict[str, str] = {}
    if not text.strip():
        return [], [], unavailable
    silent: list[SensitiveMatch] = []
    matches = _scan_page(1, text, config, reveal, unavailable, silent=silent)
    return matches, silent, _reported(unavailable, config)


def _reported(unavailable: dict[str, str], config: SensitiveConfig) -> dict[str, str]:
    """The categories that could not run and that a report owes a word on: not the silent
    ones, which it was told to say nothing of."""
    return {
        category: reason
        for category, reason in unavailable.items()
        if not (category in config.categories and config.categories[category].silent)
    }


def prepare(texts: list[str], config: SensitiveConfig) -> None:
    """Let each detector that can read a whole document ahead do so, as one batch.

    A model reads many windows at once far quicker than one at a time. The links of a
    category's chain are asked in order until one can run, as the page will be read. A
    detector that fails here fails again on the page, where the scan reports why.
    """
    asked: set[tuple[str, str | None]] = set()
    for category_id, category in config.enabled_categories.items():
        for detector_id, link in category.chain():
            read_ahead = getattr(detector_by_id(detector_id), "prepare", None)
            key = (detector_id, link.model.name if link.model is not None else None)
            if read_ahead is None or key in asked:
                break
            try:
                read_ahead(texts, DetectorContext(category_id, link))
            except DetectorUnavailableError:
                continue
            except Exception as exc:
                logging.getLogger(__name__).debug(
                    "detector %s prepare failed (will retry per page): %s", detector_id, exc
                )
            asked.add(key)
            break


def scan(document: Document, config: SensitiveConfig, reveal: bool = False) -> ScanResult:
    result = ScanResult(path=document.path, reveal_used=reveal)
    unavailable: dict[str, str] = {}
    prepare([page.text for page in document.pages if page.text.strip()], config)

    for page in document.pages:
        if not page.text.strip():
            result.unreadable_pages.append(page.number)
            continue
        result.pages_scanned += 1
        result.matches.extend(
            _scan_page(
                page.number,
                page.text,
                config,
                reveal,
                unavailable,
                result.models_used,
                silent=result.silent,
            )
        )

    for category_id, reason in _reported(unavailable, config).items():
        category = config.categories.get(category_id)
        result.unscanned_categories.append(
            UnscannedCategory(
                category=category_id,
                label=category.label if category else category_id,
                reason=reason,
            )
        )

    if reveal:
        result.reveal_blocked_categories = [
            c for c in config.masking.never_reveal if c in config.enabled_categories
        ]

    return result
