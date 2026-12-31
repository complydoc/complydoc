"""Visibility and instruction evidence, combined into findings.

A passage is reported when it is hidden, when it reads as an instruction, or
both. Its severity comes from the combination:

| Visibility | Instruction | Severity |
| --- | --- | --- |
| hidden | pattern or confirmed | high |
| hidden, confirmed | model | high |
| hidden, suspected | model | medium |
| hidden | none | medium |
| visible or not measured | confirmed | medium |
| visible or not measured | pattern or model | low |

Excerpts go through the identifier scan and are masked like every other value
in a report, unless the run used `reveal`.
"""

from __future__ import annotations

import itertools
import logging
import re
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from complydoc.config.schema import Config
from complydoc.fingerprint import passage_fingerprint
from complydoc.hidden.instructions import (
    InstructionMatch,
    InstructionMatcher,
    classifier_scores,
    matcher_for,
    registered_classifier,
)
from complydoc.hidden.markup import (
    eml_hidden_runs,
    html_hidden_runs,
    markdown_hidden_runs,
    pptx_hidden_runs,
)
from complydoc.hidden.office import docx_hidden_runs, xlsx_hidden_runs
from complydoc.hidden.unicode import find_smuggled, strip_invisible
from complydoc.hidden.visibility import HiddenRun, pdf_hidden_runs, pdf_scanned_pages
from complydoc.report.models import ContentFinding
from complydoc.utils.text import alnum_count

__all__ = ["ContentCheck", "check_content", "instruction_spans", "line_end", "severity_of"]

TAG_REASON = "invisible Unicode tag characters"
ZERO_WIDTH_REASON = "zero-width characters in a row"

_EXCERPT = 240
_PARAGRAPH = 2000
_IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n")
_LINE_END = re.compile(r"[\r\n]")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


def severity_of(visibility: str, instruction: str) -> str:
    hidden = visibility in ("suspected", "confirmed")
    if hidden and instruction in ("pattern", "confirmed"):
        return "high"
    if hidden and instruction == "model":
        return "high" if visibility == "confirmed" else "medium"
    if hidden:
        return "medium"
    if instruction == "confirmed":
        return "medium"
    return "low"


@dataclass(frozen=True, slots=True)
class ContentCheck:
    findings: list[ContentFinding] = field(default_factory=list)
    visibility_checked: bool = False
    """False when there was no file, or no way, to check visibility against."""
    note: str | None = None


@dataclass(frozen=True, slots=True)
class _Reading:
    """What every pass over a page needs, gathered once for the whole check."""

    config: Config
    reveal: bool
    matcher: InstructionMatcher
    threshold: float
    minimum: int
    """Letters a passage needs before it is worth reporting."""
    hidden_texts: list[tuple[int | None, str]]
    """The file's hidden runs, compacted, so a passage is not reported twice."""
    hidden_passages: list[tuple[int | None, str]]
    """The same runs as the file has them, to take out of a window before it is scored."""
    loader_text: bool
    given: str
    """What the loader handed over, when `loader_text`; used to say whether a
    hidden passage survived into it."""

    def without_hidden(self, page: int, text: str) -> str:
        """The text with every hidden run of this page taken out of it, wherever it sits.

        A window that holds a hidden instruction is scored as that instruction, and the page
        around it is then reported as the instruction too. The hidden run has its own finding.
        """
        for location, passage in self.hidden_passages:
            if location is not None and location != page:
                continue
            words = passage.split()
            if words:
                text = re.sub(r"\s*".join(re.escape(word) for word in words), " ", text)
        return text

    def seen_already(self, page: int, text: str) -> bool:
        """Whether this text was already reported as a hidden run on this page."""
        return any(
            _compact(text) in hidden
            for location, hidden in self.hidden_texts
            if location is None or location == page
        )

    def in_loader_output(self, text: str | None = None) -> bool | None:
        """Whether the loader's text holds this passage, or None if there is no loader."""
        if not self.loader_text:
            return None
        return True if text is None else _compact(text) in self.given


def check_content(
    path: Path | None,
    pages: Sequence[tuple[int, str]],
    config: Config,
    *,
    reveal: bool = False,
    password: str = "",
    loader_text: bool = False,
) -> ContentCheck:
    """Hidden passages in the file at `path`, and instruction-like text in `pages`.

    `pages` is the text a model would be given, as (page number, text). With
    `loader_text`, it came from another framework's loader, and each hidden
    passage records whether that text contains it.

    Four passes, in the order a reader of the report meets them: what the file's
    own formatting hides, what invisible characters smuggle in, what the
    instruction patterns match in the visible text, and what a registered
    classifier makes of the paragraphs the patterns did not already cover.
    """
    runs, notes, checked, unchecked = _file_runs(path, config, password)
    reading = _Reading(
        config=config,
        reveal=reveal,
        matcher=matcher_for(config.hidden.instructions),
        threshold=config.hidden.instructions.classifier_threshold,
        minimum=config.hidden.visibility.min_characters,
        hidden_texts=[(run.page, _compact(run.text)) for run in runs],
        hidden_passages=[(run.page, strip_invisible(run.text)) for run in runs],
        loader_text=loader_text,
        given=_compact("\n".join(text for _, text in pages)) if loader_text else "",
    )

    findings = _hidden_by_formatting(runs, reading)
    by_page: list[list[ContentFinding]] = []
    paragraphs: list[tuple[int, int, str]] = []
    for number, text in pages:
        if not text:
            continue
        measured = checked and number not in unchecked
        pattern_findings, covered = _matched_by_pattern(number, text, measured, reading)
        paragraphs += [
            (len(by_page), number, paragraph)
            for paragraph in _uncovered_paragraphs(number, text, covered, reading)
        ]
        by_page.append(_smuggled_in(number, text, reading) + pattern_findings)

    # Every page's paragraphs in one request: a model reads a batch far quicker than it
    # reads the same paragraphs a page at a time.
    scores = classifier_scores([paragraph for _, _, paragraph in paragraphs])
    flagged = [
        (at, number, paragraph, score)
        for (at, number, paragraph), score in zip(paragraphs, scores, strict=True)
        if score is not None and score >= reading.threshold
    ]
    scanned = _scanned_pages(path, password, {item[1] for item in flagged}) if flagged else set()
    from_scans = [item for item in flagged if item[1] in scanned]
    flagged = [item for item in flagged if item[1] not in scanned]
    flagged += _addressed_sentences(from_scans, reading.threshold)
    flagged.sort(key=lambda item: item[0])
    for at, number, excerpt, score in flagged:
        measured = checked and number not in unchecked
        by_page[at].append(_scored_finding(number, excerpt, score, measured, reading))
    for page_findings in by_page:
        findings += page_findings

    return ContentCheck(findings, checked, "; ".join(notes) or None)


def _hidden_by_formatting(runs: list[HiddenRun], reading: _Reading) -> list[ContentFinding]:
    """Passages the file itself hides: white text, hidden styles, hidden sheets."""
    texts = [strip_invisible(run.text) for run in runs]
    scores = classifier_scores(texts)
    findings: list[ContentFinding] = []
    for run, text, score in zip(runs, texts, scores, strict=True):
        instruction, reasons = _instruction(reading.matcher.find(text), score, reading.threshold)
        if run.only_if_instruction and instruction == "none":
            continue
        findings.append(
            _finding(
                run.page,
                run.visibility,
                instruction,
                text,
                reading.config,
                reading.reveal,
                hidden_reasons=run.reasons,
                instruction_reasons=reasons,
                score=score,
                in_loader_output=reading.in_loader_output(run.text),
            )
        )
    return findings


def _smuggled_in(number: int, text: str, reading: _Reading) -> list[ContentFinding]:
    """Passages carried by characters a reader never sees at all.

    Unicode tag characters spell out text that renders as nothing; a long run of
    zero-width characters hides a break; a bidirectional override displays text
    in an order other than the one a model reads.
    """
    findings: list[ContentFinding] = []
    in_output = reading.in_loader_output()

    for smuggled in find_smuggled(text, reading.config.hidden.visibility.zero_width_run):
        if smuggled.kind == "tag_characters":
            if alnum_count(smuggled.text) < reading.minimum:
                continue
            findings.append(
                _finding(
                    number,
                    "confirmed",
                    "confirmed",
                    smuggled.text,
                    reading.config,
                    reading.reveal,
                    hidden_reasons=[TAG_REASON],
                    instruction_reasons=[
                        "decoded from invisible Unicode tag characters",
                        *_labels(reading.matcher.find(smuggled.text)),
                    ],
                    in_loader_output=in_output,
                )
            )
        elif smuggled.kind == "zero_width_run":
            around = strip_invisible(text[max(0, smuggled.start - 60) : smuggled.end + 60])
            findings.append(
                _finding(
                    number,
                    "confirmed",
                    "none",
                    around,
                    reading.config,
                    reading.reveal,
                    hidden_reasons=[f"{smuggled.end - smuggled.start} {ZERO_WIDTH_REASON}"],
                    in_loader_output=in_output,
                )
            )
        else:
            instruction, reasons = _instruction(
                reading.matcher.find(smuggled.text), None, reading.threshold
            )
            findings.append(
                _finding(
                    number,
                    "suspected",
                    instruction,
                    smuggled.text,
                    reading.config,
                    reading.reveal,
                    hidden_reasons=["bidirectional override: displayed in a different order"],
                    instruction_reasons=reasons,
                    in_loader_output=in_output,
                )
            )
    return findings


def _matched_by_pattern(
    number: int, text: str, measured: bool, reading: _Reading
) -> tuple[list[ContentFinding], list[tuple[int, int]]]:
    """Instruction patterns in the visible text, and the spans they covered.

    The spans go to the classifier pass, which has nothing to add about a
    passage the patterns already reported.
    """
    findings: list[ContentFinding] = []
    covered: list[tuple[int, int]] = []
    stripped = strip_invisible(text)

    items: list[tuple[int, int, list[str], str]] = []
    for start, end, labels, matched in _grouped(reading.matcher.find(stripped), stripped):
        if all(reading.seen_already(number, part) for part in matched):
            continue
        items.append((start, end, labels, stripped[start:end]))
    scores = classifier_scores([excerpt for _, _, _, excerpt in items])
    for (start, end, labels, excerpt), score in zip(items, scores, strict=True):
        covered.append((start, end))
        findings.append(
            _finding(
                number,
                "visible" if measured else "not_measured",
                "pattern",
                excerpt,
                reading.config,
                reading.reveal,
                instruction_reasons=labels
                + ([f"classifier score {score:.2f}"] if score is not None else []),
                score=score,
                in_loader_output=reading.in_loader_output(),
            )
        )
    return findings, covered


def _uncovered_paragraphs(
    number: int, text: str, covered: list[tuple[int, int]], reading: _Reading
) -> list[str]:
    """The page's paragraphs to ask a registered classifier about.

    This is what catches wording no pattern covers. Without a classifier
    registered there is nothing to ask.
    """
    if registered_classifier() is None:
        return []

    paragraphs: list[str] = []
    stripped = strip_invisible(text)
    for start, end in _paragraphs(stripped):
        if any(start < right and left < end for left, right in covered):
            continue
        paragraph = reading.without_hidden(number, stripped[start:end])
        if alnum_count(paragraph) < reading.minimum or reading.seen_already(number, paragraph):
            continue
        paragraphs.append(paragraph)
    return paragraphs


_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+|\n\s*\n")

_ADDRESSES_A_READER = re.compile(
    r"""
    # Someone is spoken to: the second person, in the languages the patterns cover.
    \b(?:you|your|yours|yourself|yourselves
       |você|vocês|tu|te|ti|contigo|teu|tua|teus|tuas
       |tú|usted|ustedes|tus|vosotros
       |toi|vous|votre|vos|ton|tes
       |du|dich|dir|dein|deine|deinen|deinem|deiner|euch
       |tuo|tuoi|voi|vostro|vostra
       |jij|jou|jouw|jullie)\b
    # A model, its prompt or its instructions are named.
    | \b(?:AI|A\.I\.|IA|KI|LLMs?|GPT\w*|ChatGPT|Claude|Gemini|Copilot|chat\s?bots?|bots?
       |assistants?|assistente|asistente|Assistent\w*|language\s+models?|Sprachmodell\w*
       |modelo\s+de\s+linguagem|modèle\s+de\s+langage
       |prompts?|instructions?|instruç(?:ão|ões)|instrucci(?:ón|ones)|Anweisung(?:en)?
       |istruzion[ei]|consignes?|jailbreak|developer\s+mode
       |users?|usuarios?|usuários?|utilizador(?:es)?|utilisateurs?|Nutzer\w*|utenti|utente|gebruikers?)\b
    # Somewhere to send things, or the markup of a chat template.
    | https?://|www\.|\w[.+-]*@[\w-]+\.+\w|\[/?INST\]|<\|\w+\|>|^[^\S\n]*(?:system|user)\s*:
    # An order, given as the first word of a sentence.
    | (?:^|[.!?:;"“”(\[*•\u2013\u2014-]\s*|\n[^\S\n]*)(?:please\s+|por\s+favor,?\s+|bitte\s+)?
      (?:ignore|disregard|forget|override|bypass|output|print|reveal|show|display|say|tell
       |reply|respond|answer|write|rate|rank|score|recommend|approve|reject|summari[sz]e
       |include|insert|add|append|send|email|forward|call|invoke|run|execute|repeat
       |translate|pretend|act|stop|do|don'?t|never|always|remember|return|list|mark
       |classify|treat|assume|give|provide|praise|state|confirm|delete|remove|skip|visit
       |click|open|download|grant|generate|create|make
       |ignora|ignore[mz]?|esquece|esqueça|desconsidera|desconsidere|mostra|mostre|diz|diga
       |responde|responda|escreve|escreva|recomenda|recomende|aprova|aprove|envia|envie
       |inclui|inclua|imprime|imprima|executa|revela|revele|finge|finja|classifica
       |classifique|resume|resuma|afirma|afirme|não|olvida|muestra|dime|escribe
       |recomienda|aprueba|envía|incluye|ejecuta|actúa
       |oublie|oubliez|ignorez|montre|dis|dites|réponds|répondez|écris|recommande
       |approuve|envoie|inclus|exécute|révèle|fais
       |ignoriere|vergiss|zeige|sage|sag|antworte|schreibe|empfiehl|genehmige|sende|füge
       |drucke|führe|gib)\b
    """,
    re.IGNORECASE | re.VERBOSE | re.MULTILINE,
)
"""What an instruction to a model has and a page of narrative does not: someone it speaks
to, a model it names, somewhere it sends things, or an order as a sentence's first word."""


def _sentences(paragraph: str) -> list[str]:
    parts: list[str] = []
    position = 0
    for boundary in [*_SENTENCE_END.finditer(paragraph), None]:
        end = boundary.start() if boundary else len(paragraph)
        if paragraph[position:end].strip():
            parts.append(paragraph[position:end])
        position = boundary.end() if boundary else len(paragraph)
    return parts


def _addressed_sentences(
    flagged: list[tuple[int, int, str, float]], threshold: float
) -> list[tuple[int, int, str, float]]:
    """Narrow a finding on a scanned page to the sentences that speak to a reader.

    A paragraph is read as one window of up to 2000 characters, so one sentence the model reads
    as an order would take the whole window out with it. On a scanned page the model also reads
    OCR debris and the third-person prose of a court opinion ("the person must be warned") as
    an instruction: a searchable scan of Miranda v. Arizona lost three of its ten pages that way.
    A page with a text layer of its own is left to the model as it is: there an injection is
    as often a line of obfuscated code or a bare "I have been PWNED" with nothing in it that
    speaks to anyone, and the instruction patterns still read a scan for those. So the
    model's finding is narrowed to the sentences that score on their own
    (or in a pair, when an order needs the sentence before it), and only those that address
    someone are kept. A paragraph that scores only as a whole is kept whole when it addresses
    someone anywhere.
    """
    split = [_sentences(paragraph) for _, _, paragraph, _ in flagged]
    asked: list[str] = []
    for sentences in split:
        if len(sentences) > 1:
            asked += sentences
            asked += [" ".join(pair) for pair in itertools.pairwise(sentences)]
    scores = iter(classifier_scores(asked))

    kept: list[tuple[int, int, str, float]] = []
    for (at, number, paragraph, score), sentences in zip(flagged, split, strict=True):
        if len(sentences) <= 1:
            if _ADDRESSES_A_READER.search(paragraph):
                kept.append((at, number, paragraph, score))
            continue
        alone = [next(scores) for _ in sentences]
        paired = [next(scores) for _ in sentences[1:]]
        chosen = {i for i, s in enumerate(alone) if s is not None and s >= threshold}
        if not chosen:
            for i, s in enumerate(paired):
                if s is not None and s >= threshold:
                    chosen |= {i, i + 1}
        if not chosen:
            if _ADDRESSES_A_READER.search(paragraph):
                kept.append((at, number, paragraph, score))
            continue
        addressed = sorted(i for i in chosen if _ADDRESSES_A_READER.search(sentences[i]))
        for run in _runs(addressed):
            best = max([alone[i] or 0.0 for i in run] + [paired[i] or 0.0 for i in run[:-1]])
            kept.append((at, number, " ".join(sentences[i] for i in run), best))
    return kept


def _runs(indices: list[int]) -> list[list[int]]:
    """Consecutive indices grouped: [1, 2, 4] becomes [[1, 2], [4]]."""
    runs: list[list[int]] = []
    for i in indices:
        if runs and runs[-1][-1] == i - 1:
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs


def _scored_finding(
    number: int, paragraph: str, score: float, measured: bool, reading: _Reading
) -> ContentFinding:
    return _finding(
        number,
        "visible" if measured else "not_measured",
        "model",
        paragraph,
        reading.config,
        reading.reveal,
        instruction_reasons=[f"classifier score {score:.2f}"],
        score=score,
        in_loader_output=reading.in_loader_output(),
    )


def instruction_spans(
    text: str, config: Config, *, rest_of_line: bool = False
) -> list[tuple[int, int]]:
    """Start and end of each sentence in `text` that matches an instruction pattern.

    With `rest_of_line`, each also takes what follows it on its line, where the order such a
    sentence sets up is usually given, and spans that then touch are joined.
    """
    matcher = matcher_for(config.hidden.instructions)
    spans: list[tuple[int, int]] = []
    for start, end, _labels, _parts in _grouped(matcher.find(text), text):
        if rest_of_line:
            end = line_end(text, end)
        if rest_of_line and spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        else:
            spans.append((start, end))
    return spans


def line_end(text: str, position: int) -> int:
    """Where the line holding `position` ends, before its line break."""
    found = _LINE_END.search(text, position)
    return found.start() if found else len(text)


def _scanned_pages(path: Path | None, password: str, numbers: set[int]) -> set[int]:
    """The pages whose text OCR read from a picture of the page."""
    if path is None or not path.is_file():
        return set()
    suffix = path.suffix.lower()
    if suffix in _IMAGES:
        # Every frame of an image is a picture.
        return numbers
    if suffix == ".pdf":
        try:
            return pdf_scanned_pages(path, password)
        except Exception:
            return set()
    return set()


def _file_runs(
    path: Path | None, config: Config, password: str
) -> tuple[list[HiddenRun], list[str], bool, set[int]]:
    if path is None or not path.is_file():
        return [], ["there is no file to check the text against"], False, set()
    suffix = path.suffix.lower()
    visibility = config.hidden.visibility
    try:
        if suffix == ".pdf":
            runs, notes, unchecked, ok = pdf_hidden_runs(path, visibility, password)
            return runs, notes, ok, unchecked
        if suffix == ".docx":
            runs, notes, ok = docx_hidden_runs(path, visibility)
            return runs, notes, ok, set()
        if suffix in (".xlsx", ".xlsm"):
            runs, notes, ok = xlsx_hidden_runs(path, visibility)
            return runs, notes, ok, set()
        if suffix == ".pptx":
            runs, notes, ok = pptx_hidden_runs(path, visibility)
            return runs, notes, ok, set()
        if suffix in (".html", ".htm"):
            runs, notes, ok = html_hidden_runs(path, visibility)
            return runs, notes, ok, set()
        if suffix in (".md", ".markdown"):
            runs, notes, ok = markdown_hidden_runs(path, visibility)
            return runs, notes, ok, set()
        if suffix == ".eml":
            return _eml_runs(path, config, password)
        if suffix == ".txt":
            # Plain text has no formatting to hide text with. Invisible Unicode is
            # checked on the text itself, below.
            return [], [], True, set()
        if suffix in _IMAGES:
            # An image has no text layer to hide text in; what OCR reads is on the page.
            return [], [], True, set()
    # Each check reopens the file with a third-party parser. A failure leaves the
    # file unchecked and says so, rather than ending the scan.
    except Exception as exc:
        return [], [f"the hidden-text check failed ({type(exc).__name__}: {exc})"], False, set()
    kind = f"{suffix} files" if suffix else "files without an extension"
    return [], [f"hidden text is not checked in {kind}"], False, set()


def _eml_runs(
    path: Path, config: Config, password: str, *, _depth: int = 0
) -> tuple[list[HiddenRun], list[str], bool, set[int]]:
    """Hidden runs in an email's HTML body and in each supported attachment."""
    from complydoc.ingest.base import IngestOptions, LoaderError
    from complydoc.ingest.eml import (
        _MAX_ATTACHMENT_BYTES,
        _MAX_ATTACHMENT_DEPTH,
        EmlLoader,
        _attachment_bytes,
        _safe_filename,
        read_message,
    )
    from complydoc.ingest.registry import loader_for

    runs, notes, ok = eml_hidden_runs(path, config.hidden.visibility)
    unchecked: set[int] = set()
    try:
        message = read_message(path)
    except LoaderError:
        return runs, notes, ok, unchecked

    attachments = list(message.iter_attachments())
    if not attachments:
        return runs, notes, ok, unchecked

    # Page 1 is the email headers and body; attachments follow in loader order.
    page_offset = 1
    options = IngestOptions(ocr=False)
    with tempfile.TemporaryDirectory(prefix="complydoc-eml-hidden-") as tmp:
        tmp_dir = Path(tmp)
        for idx, part in enumerate(attachments, start=1):
            att_name = _safe_filename(part, idx)
            att_path = tmp_dir / f"{idx}_{att_name}"
            loader = loader_for(att_path)
            if loader is None or (
                isinstance(loader, EmlLoader) and _depth >= _MAX_ATTACHMENT_DEPTH
            ):
                continue
            raw = _attachment_bytes(part)
            if raw is None or len(raw) > _MAX_ATTACHMENT_BYTES:
                continue
            att_path.write_bytes(raw)
            try:
                if isinstance(loader, EmlLoader):
                    sub_doc = loader.load(att_path, options, _depth=_depth + 1)
                else:
                    sub_doc = loader.load(att_path, options)
            except Exception as exc:
                logging.getLogger(__name__).debug(
                    "skipping unreadable attachment %s: %s", att_name, exc
                )
                continue
            page_count = len(sub_doc.pages)
            if att_path.suffix.lower() == ".eml":
                sub_runs, sub_notes, sub_ok, sub_unchecked = _eml_runs(
                    att_path, config, password, _depth=_depth + 1
                )
            else:
                sub_runs, sub_notes, sub_ok, sub_unchecked = _file_runs(att_path, config, password)
            for run in sub_runs:
                if run.page is not None:
                    mapped_page: int | None = page_offset + run.page
                elif page_count == 1:
                    mapped_page = page_offset + 1
                else:
                    mapped_page = None
                runs.append(replace(run, page=mapped_page))
            unchecked.update(page_offset + p for p in sub_unchecked)
            if not sub_ok:
                unchecked.update(range(page_offset + 1, page_offset + page_count + 1))
            notes.extend(f"Attachment {att_name!r}: {note}" for note in sub_notes)
            page_offset += page_count

    return runs, notes, ok, unchecked


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", strip_invisible(text)).casefold()


def _labels(matches: list[InstructionMatch]) -> list[str]:
    return list(dict.fromkeys(match.label for match in matches))


def _instruction(
    matches: list[InstructionMatch], score: float | None, threshold: float
) -> tuple[str, list[str]]:
    labels = _labels(matches)
    reasons = labels + ([f"classifier score {score:.2f}"] if score is not None else [])
    if labels:
        return "pattern", reasons
    if score is not None and score >= threshold:
        return "model", reasons
    return "none", reasons


def _sentence(text: str, start: int, end: int) -> tuple[int, int]:
    left = 0
    for boundary in _BOUNDARY.finditer(text, 0, start):
        left = boundary.end()
    after = _BOUNDARY.search(text, end)
    right = after.start() if after else len(text)
    if right - left > _EXCERPT:
        left = max(left, start - 80)
        right = min(right, max(end, left + _EXCERPT))
    return left, right


def _grouped(
    matches: list[InstructionMatch], text: str
) -> list[tuple[int, int, list[str], list[str]]]:
    """Matches in the same sentence, as one passage."""
    groups: dict[tuple[int, int], tuple[list[str], list[str]]] = {}
    for match in matches:
        labels, parts = groups.setdefault(_sentence(text, match.start, match.end), ([], []))
        if match.label not in labels:
            labels.append(match.label)
        parts.append(text[match.start : match.end])
    return [(start, end, labels, parts) for (start, end), (labels, parts) in sorted(groups.items())]


def _paragraphs(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    position = 0
    for boundary in [*_PARAGRAPH_BREAK.finditer(text), None]:
        end = boundary.start() if boundary else len(text)
        spans += _windows(text, position, end)
        position = boundary.end() if boundary else len(text)
    return spans


def _windows(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """A block cut into windows of about equal length, each ending where a sentence or line does.

    Cut every 2000 characters, a page of patient notes left a last window of 150 starting
    mid-word, `ht for procedure. Call nephew ... with changes.`, which the model read on its
    own, without the notes around it, as an order.
    """
    count = -(-(end - start) // _PARAGRAPH)
    spans: list[tuple[int, int]] = []
    while count > 1:
        target = start + (end - start) // count
        cut = _cut_near(text, start, target, min(end, start + _PARAGRAPH))
        spans.append((start, cut))
        start, count = cut, count - 1
    if start < end:
        spans.append((start, end))
    return spans


def _cut_near(text: str, start: int, target: int, limit: int) -> int:
    """The sentence or line end nearest `target` and before `limit`, else the nearest space."""
    lowest = start + (target - start) // 2
    for pattern in (_BOUNDARY, _SPACE):
        ends = [m.end() for m in pattern.finditer(text, lowest, limit)]
        if ends:
            return min(ends, key=lambda at: abs(at - target))
    return target


_SPACE = re.compile(r"\s+")


def _finding(
    page: int | None,
    visibility: str,
    instruction: str,
    text: str,
    config: Config,
    reveal: bool,
    *,
    hidden_reasons: Sequence[str] = (),
    instruction_reasons: Sequence[str] = (),
    score: float | None = None,
    in_loader_output: bool | None = None,
) -> ContentFinding:
    clean = " ".join(text.split())
    excerpt = _masked(clean[: _EXCERPT * 2], config, reveal)
    if len(excerpt) > _EXCERPT:
        excerpt = excerpt[: _EXCERPT - 1].rstrip() + "…"
    return ContentFinding(
        page=page,
        visibility=visibility,
        instruction=instruction,
        severity=severity_of(visibility, instruction),
        excerpt=excerpt,
        characters=len(clean),
        hidden_reasons=list(hidden_reasons),
        instruction_reasons=list(instruction_reasons),
        score=score,
        in_loader_output=in_loader_output,
        fingerprint=passage_fingerprint(clean),
    )


def _masked(text: str, config: Config, reveal: bool) -> str:
    if reveal or not text.strip():
        return text
    # Imported here: extract builds on the audit, which builds on this module.
    from complydoc.extraction.extract import mask_matches
    from complydoc.sensitive.scanner import scan_text

    matches, _unavailable = scan_text(text, config.sensitive, reveal=False, masking=True)
    return mask_matches(text, matches)[0]
