"""Text out of documents, with the identifiers covered over.

    import complydoc as cd

    result = cd.extract_text("~/contracts")
    for chunk in result.chunks:
        send_to_model(chunk.text)        # identifiers replaced with mask characters
        budget += chunk.tokens

    for gap in result.warnings:
        log.warning("%s: %s", gap.kind, gap.detail)

This is the audit turned around. The report says what a folder is like; this
hands back the folder's own words, ready to go somewhere else, with everything
the scan would have reported replaced by mask characters.

**It does not go through the report.** A report truncates long pages, so the
documents are loaded and scanned directly and the text comes back whole.

**Every count says how good it is.** A token figure from the real encoding and
a token figure from dividing by four are both numbers, and only one of them can
be budgeted against. `chunk.token_fidelity` says which this is.

**It says what it could not get, and what it cannot promise.** A page nothing
could be read off, a file that would not open, a category that could not be
scanned at all — and, every time masking runs, that some categories are found
by a statistical model.

That last warning is the one to read. A card number is masked because it passed
a checksum; a person's name is masked because a model thought it was one, and
models miss. On the sample document that ships with this tool the model finds
"John Smith" and misses "Jane Doe" on the line above it. Masked text is a great
deal safer than the original and it is not a guarantee, so nothing here says it
is.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from complydoc.config.schema import Config, TokenizerSpec
from complydoc.cost.tokenizer import count_tokens
from complydoc.ingest.base import Document, IngestOptions, SkipRecord
from complydoc.ingest.discovery import discover
from complydoc.ingest.extractors.registry import DEFAULT_EXTRACTOR
from complydoc.ingest.registry import load_document
from complydoc.sensitive.base import EVIDENCE_ORDER, SensitiveMatch
from complydoc.sensitive.scanner import ScanResult, masking_matches, scan
from complydoc.utils.files import relative_to_root
from complydoc.utils.text import line_starts

__all__ = ["Chunk", "ExtractionWarning", "TextResult", "extract_text"]

MASKING_INCOMPLETE = "masking_incomplete"
"""An identifier category could not be scanned at all, so none were covered.

The most serious of the warnings. Everything else means content is missing;
this means content a caller believes is masked is not.
"""

MASKING_BEST_EFFORT = "masking_best_effort"
"""Some categories are found by a model, which misses.

Raised whenever masking runs at all, because it is always true and it is the
thing a caller most needs to have been told. Names and organisations have no
checksum to pass, so they are recognised statistically: the text that comes
back is far safer than the original and is not certified clean.
"""

UNREADABLE_DOCUMENT = "unreadable_document"
"""A file that could not be opened at all. None of its content is here."""

UNREADABLE_PAGE = "unreadable_page"
"""A page nothing could be read off. Usually a scan with OCR turned off."""

TEXT_ESTIMATED_TOKENS = "estimated_tokens"
"""No local encoding was available, so token counts are a character estimate."""


@dataclass(frozen=True, slots=True)
class Chunk:
    """One piece of a document's text, and what is known about it."""

    document: str
    """Path relative to the folder that was asked for."""
    page: int
    part: int
    """1 unless the page was split to fit `max_tokens`."""
    text: str
    tokens: int
    token_fidelity: str
    """'exact', 'approximate' (a real encoding, another provider's) or 'estimated'."""
    encoding: str
    masked: int
    """How many identifiers were covered over in this chunk."""
    masked_confirmed: int
    """How many of those passed a checksum.

    The difference between the two is the part of the masking that is best
    effort. A chunk where they are equal had nothing guessed in it.
    """
    source: str
    """'native' where the text was on the page, 'ocr' where it was recognised."""


@dataclass(frozen=True, slots=True)
class ExtractionWarning:
    """Something the caller needs to know before using the text."""

    kind: str
    detail: str
    document: str | None = None
    page: int | None = None

    @property
    def hides_content(self) -> bool:
        """Whether this warning means text is missing from the result."""
        return self.kind in {UNREADABLE_DOCUMENT, UNREADABLE_PAGE}


@dataclass(frozen=True, slots=True)
class TextResult:
    """Everything read, in order, with what could not be read alongside it."""

    chunks: list[Chunk] = field(default_factory=list)
    warnings: list[ExtractionWarning] = field(default_factory=list)
    masked: bool = True
    documents_read: int = 0
    documents_skipped: int = 0

    @property
    def text(self) -> str:
        """Every chunk joined, for the common case of wanting the lot."""
        return "\n\n".join(chunk.text for chunk in self.chunks)

    @property
    def tokens(self) -> int:
        return sum(chunk.tokens for chunk in self.chunks)

    @property
    def masked_count(self) -> int:
        return sum(chunk.masked for chunk in self.chunks)

    @property
    def complete(self) -> bool:
        """Whether everything in the folder reached this result.

        False when a file or a page could not be read.
        """
        return not any(w.hides_content for w in self.warnings)

    @property
    def all_categories_scanned(self) -> bool:
        """Whether every configured identifier category ran.

        True means no category was skipped. Categories found by a model can
        still miss values; `MASKING_BEST_EFFORT` says so every time masking runs.
        """
        return not any(w.kind == MASKING_INCOMPLETE for w in self.warnings)

    @property
    def guaranteed(self) -> list[Chunk]:
        """The chunks whose identifiers were all confirmed by a checksum.

        Empty unless `mask` ran. Use it where a wrong answer is expensive
        enough that best effort is not good enough — and read
        `all_categories_scanned` first.
        """
        return [c for c in self.chunks if c.masked and c.masked == c.masked_confirmed]


def mask_matches(
    text: str, matches: list[SensitiveMatch], placed: list[Placed] | None = None
) -> tuple[str, int, int]:
    """Replace each found identifier with its masked form.

    Returns the text, how many were replaced, and how many of those passed a
    checksum — the difference being the part of the masking that rests on a
    model's judgement.

    Matches can overlap. The detectors are
    independent, so a card number that passed a checksum and a name a model
    thought it saw can claim the same characters: on a line reading
    `Card 4111 1111 1111 1111` the model calls `Card 4111` an organisation.
    Replacing them one after another let the weaker of the two write back over
    the stronger and put four digits of a card number into the clear.

    So this works a character at a time, strongest evidence first, and never
    writes where something has already been masked. Masking preserves length —
    separators are kept so an identifier keeps its shape — which makes each
    masked string index-aligned with the characters it covers, so taking part
    of one is exact. A malformed mask falls back to one bullet per character.

    Given `placed`, each stretch of text covered is added to it: where it starts and ends,
    and the matches that cover it, strongest first. Matches that overlap are one stretch,
    so a value revealed later never brings a stronger one's characters with it unseen.
    """
    if not matches:
        return text, 0, 0

    # A match is placed by line and column, and may run on past its line: an IBAN a
    # narrow column wrapped is one value over two lines. It is covered where it lies in
    # the whole text, and the line breaks inside it stay, so the lines are as they were.
    starts = line_starts(text)
    chars = list(text)
    covered: set[int] = set()
    replaced = 0
    confirmed = 0

    for match in sorted(matches, key=_strength):
        index = match.line - 1
        if not 0 <= index < len(starts) or match.column < 0:
            continue
        start = starts[index] + match.column
        end = start + match.length
        if end > len(chars):
            continue

        if placed is not None and start < end:
            # Even a fully covered match can forbid revealing the surrounding value.
            _place(placed, start, end, match)
        free = [position for position in range(start, end) if position not in covered]
        if not free:
            # Wholly inside something already masked. Counting it would say two
            # things were covered where one was.
            continue

        aligned = len(match.masked) == match.length
        for position in free:
            if chars[position] not in "\r\n":
                chars[position] = match.masked[position - start] if aligned else "•"
        covered.update(range(start, end))
        replaced += 1
        if match.evidence == "confirmed":
            confirmed += 1

    return "".join(chars), replaced, confirmed


@dataclass(slots=True)
class Placed:
    """A stretch of a page's text that was masked, and what was found there."""

    start: int
    end: int
    matches: list[SensitiveMatch]


def _place(placed: list[Placed], start: int, end: int, match: SensitiveMatch) -> None:
    """Add a covered stretch, joined with every stretch it overlaps."""
    overlapping = [p for p in placed if p.start < end and start < p.end]
    if not overlapping:
        placed.append(Placed(start, end, [match]))
        return
    first = overlapping[0]
    for other in overlapping[1:]:
        first.matches.extend(other.matches)
        placed.remove(other)
    first.start = min(start, *(p.start for p in overlapping))
    first.end = max(end, *(p.end for p in overlapping))
    first.matches.append(match)


def _strength(match: SensitiveMatch) -> tuple[int, int, int]:
    """Sort key: the best-evidenced match claims its characters first."""
    rank = EVIDENCE_ORDER.index(match.evidence) if match.evidence in EVIDENCE_ORDER else 99
    return rank, match.line, match.column


def _split(text: str, spec: TokenizerSpec, max_tokens: int) -> list[str]:
    """Break a page into pieces of at most `max_tokens`, at paragraph breaks.

    Paragraphs first, then lines, and a line longer than the budget on its own
    is passed through whole.
    """
    if count_tokens(text, spec).tokens <= max_tokens:
        return [text]

    pieces: list[str] = []
    current: list[str] = []
    for block in _blocks(text):
        candidate = "\n\n".join([*current, block])
        if current and count_tokens(candidate, spec).tokens > max_tokens:
            pieces.append("\n\n".join(current))
            current = [block]
        else:
            current.append(block)
    if current:
        pieces.append("\n\n".join(current))
    return pieces or [text]


def _blocks(text: str) -> list[str]:
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    return paragraphs if len(paragraphs) > 1 else [ln for ln in text.split("\n") if ln.strip()]


def tokenizer_for(config: Config, model: str | None) -> TokenizerSpec:
    """The encoding to count with: the named model's, or the headline one's."""
    wanted = model or config.pricing.compare.headline_model
    entry = config.pricing.model_by_id(wanted)
    if entry is not None:
        return entry.tokenizer
    usable = config.pricing.usable_models
    if usable:
        return usable[0].tokenizer
    # Nothing configured to count against. A count from some encoding, labelled
    # as another provider's, beats refusing to give one at all.
    return TokenizerSpec(
        encoding="cl100k_base",
        fidelity="approximate",
        approximation_note="no model is configured, so this is another provider's encoding",
    )


def _skipped_warnings(skipped: list[SkipRecord], root: Path) -> list[ExtractionWarning]:
    """Files discovery found and could not hand over."""
    return [
        ExtractionWarning(
            kind=UNREADABLE_DOCUMENT,
            detail=record.reason,
            document=relative_to_root(record.path, root),
        )
        for record in skipped
    ]


def _unscanned_warnings(found: ScanResult, already_said: set[str]) -> list[ExtractionWarning]:
    """Categories the scan could not look for, said once for the whole run.

    Masked text with a category missing still carries identifiers of that kind,
    and the caller is about to send it somewhere.
    """
    warnings: list[ExtractionWarning] = []
    for entry in found.unscanned_categories:
        if entry.category in already_said:
            continue
        already_said.add(entry.category)
        warnings.append(
            ExtractionWarning(
                kind=MASKING_INCOMPLETE,
                detail=(
                    f"{entry.label} was not scanned for ({entry.reason}), so the "
                    f"text may still carry identifiers of that kind"
                ),
            )
        )
    return warnings


def _document_chunks(
    document: Document,
    relative: str,
    found: ScanResult | None,
    spec: TokenizerSpec,
    *,
    mask: bool,
    ocr: bool,
    max_tokens: int | None,
    placed: dict[int, tuple[str, list[Placed]]] | None = None,
) -> tuple[list[Chunk], list[ExtractionWarning]]:
    """One document's pages as chunks, and what could not be read off them.

    Given `placed`, each page's original text and the stretches masked in it are kept
    there by page number, for a value a person later allows to be read.
    """
    by_page: dict[int, list[SensitiveMatch]] = {}
    for match in masking_matches(found.matches, found.silent) if found is not None else []:
        by_page.setdefault(match.page, []).append(match)

    chunks: list[Chunk] = []
    warnings: list[ExtractionWarning] = []
    for page in document.pages:
        text = page.text or page.ocr_text
        if not text.strip():
            warnings.append(
                ExtractionWarning(
                    kind=UNREADABLE_PAGE,
                    detail=(
                        "nothing could be read off this page" + ("" if ocr else "; OCR was not run")
                    ),
                    document=relative,
                    page=page.number,
                )
            )
            continue

        stretches: list[Placed] | None = [] if placed is not None else None
        body, replaced, confirmed = (
            mask_matches(text, by_page.get(page.number, []), stretches) if mask else (text, 0, 0)
        )
        if placed is not None and stretches is not None:
            placed[page.number] = (text, sorted(stretches, key=lambda p: p.start))
        parts = _split(body, spec, max_tokens) if max_tokens else [body]
        for index, part in enumerate(parts, start=1):
            counted = count_tokens(part, spec)
            chunks.append(
                Chunk(
                    document=relative,
                    page=page.number,
                    part=index,
                    text=part,
                    tokens=counted.tokens,
                    token_fidelity=counted.fidelity,
                    encoding=counted.encoding,
                    # Counted against the page, so the second part of a split
                    # page does not report the same masking over again.
                    masked=replaced if index == 1 else 0,
                    masked_confirmed=confirmed if index == 1 else 0,
                    source=page.text_source,
                )
            )
    return chunks, warnings


def _closing_warnings(
    settings: Config, chunks: list[Chunk], spec: TokenizerSpec, *, mask: bool
) -> list[ExtractionWarning]:
    """What the caller should know about the text as a whole before sending it."""
    warnings: list[ExtractionWarning] = []

    # Said every time masking runs, because it is true every time and it is the
    # thing a caller most needs to have been told before sending the text on.
    guessed = sorted(
        entry.label
        for entry in settings.sensitive.enabled_categories.values()
        if entry.model_backed
    )
    if mask and guessed and chunks:
        warnings.append(
            ExtractionWarning(
                kind=MASKING_BEST_EFFORT,
                detail=(
                    f"{', '.join(guessed).lower()} are recognised by a statistical model, "
                    f"so some will have been missed"
                ),
            )
        )

    if chunks and chunks[0].token_fidelity == "estimated":
        warnings.append(
            ExtractionWarning(
                kind=TEXT_ESTIMATED_TOKENS,
                detail=(
                    f"no local encoding for {spec.encoding}, so token counts are "
                    f"a character estimate"
                ),
            )
        )
    return warnings


def extract_text(
    target: str | Path,
    *,
    config: Config | None = None,
    mask: bool = True,
    reveal: bool = False,
    ocr: bool = True,
    ocr_pictures: bool = False,
    recurse: bool = True,
    password: str = "",
    extractor: str | None = None,
    model: str | None = None,
    max_tokens: int | None = None,
    _placed: dict[int, tuple[str, list[Placed]]] | None = None,
    _before_scan: Callable[[Document], None] | None = None,
) -> TextResult:
    """Read a folder's text, masked, with token counts and what went wrong.

    `ocr` is on by default here, unlike the audit, so scanned pages are read.
    `ocr_pictures=True` also reads the pictures on pages that have a text layer, such as a table
    saved as an image, and adds what they say after the page's text.

    `mask=False` returns the text as the page says it, with no scan run at all.
    `reveal=True` runs the scan and reports the counts while leaving the values
    in place.

    `_placed` is for complydoc's own reading of one file, which numbers what it masked, and
    `_before_scan` changes each document before it is masked, as a vision reading does.
    """
    from complydoc.config.loader import load_config

    settings = config or load_config()
    root = Path(target).expanduser()
    if not root.exists():
        raise FileNotFoundError(f"no such file or folder: {root}")

    files, skipped = discover(root, recurse=recurse)
    spec = tokenizer_for(settings, model)
    options = IngestOptions(
        ocr=ocr,
        ocr_pictures=ocr_pictures,
        password=password,
        extractor=extractor or DEFAULT_EXTRACTOR,
    )

    warnings = _skipped_warnings(skipped, root)
    chunks: list[Chunk] = []
    read = 0
    said_unscanned: set[str] = set()

    for path in files:
        relative = relative_to_root(path, root)
        try:
            document = load_document(path, options)
        # As in an audit, a parser failure on one file is a warning, not the end.
        except Exception as exc:
            warnings.append(
                ExtractionWarning(
                    kind=UNREADABLE_DOCUMENT,
                    detail=f"{type(exc).__name__}: {exc}",
                    document=relative,
                )
            )
            continue
        read += 1
        if _before_scan is not None:
            _before_scan(document)

        found = scan(document, settings.sensitive, reveal=reveal) if mask or reveal else None
        if found is not None:
            warnings += _unscanned_warnings(found, said_unscanned)
        page_chunks, page_warnings = _document_chunks(
            document,
            relative,
            found,
            spec,
            mask=mask,
            ocr=ocr,
            max_tokens=max_tokens,
            placed=_placed,
        )
        chunks += page_chunks
        warnings += page_warnings

    warnings += _closing_warnings(settings, chunks, spec, mask=mask)

    return TextResult(
        chunks=chunks,
        warnings=warnings,
        masked=mask and not reveal,
        documents_read=read,
        documents_skipped=len(skipped),
    )
