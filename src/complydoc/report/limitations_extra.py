"""Verification, pricing, and sidecar-file limitation builders for audit reports."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from complydoc.config.loader import StalenessWarning
from complydoc.config.schema import Config
from complydoc.report.models import (
    CategorySummary,
    ConceptSummary,
    DocumentReport,
    IgnoreSummary,
    Limitation,
    RunMetadata,
)
from complydoc.utils.text import count, plural

__all__ = [
    "_cost_scope",
    "_imported_prices",
    "_price_provenance",
    "_token_counting",
    "_verification",
    "_volume_extrapolation",
    "category_limitations",
    "concept_limitations",
    "ignore_limitations",
]


def _pages_with(documents: list[DocumentReport], status: str) -> tuple[int, list[str]]:
    """How many verified pages have `status`, and in which documents."""
    total = 0
    affected: list[str] = []
    for document in documents:
        if document.verification is None:
            continue
        found = document.verification.count(status)
        if found:
            total += found
            affected.append(document.relative_path)
    return total, affected


def _verification(run: RunMetadata, documents: list[DocumentReport]) -> list[Limitation]:
    """What a vision read of the pages covered, and what it could not settle."""
    limitations: list[Limitation] = []
    verified = [d for d in documents if d.verification is not None]
    if run.verify_model is None or not verified:
        return limitations
    model = run.verify_model

    disagree, affected = _pages_with(verified, "disagrees")
    if disagree:
        limitations.append(
            Limitation(
                area="Pages a vision model read differently",
                statement=(
                    f"{model} read words on {count(disagree, 'page')} that the kept reading "
                    f"does not have. Every finding on those pages was made from the kept "
                    f"reading, so what is missing from it was never scanned. The Documents "
                    f"page puts the two readings side by side."
                ),
                affected=affected,
                severity="important",
            )
        )

    filled, affected = _pages_with(verified, "filled")
    if filled:
        limitations.append(
            Limitation(
                area="Pages read only by a vision model",
                statement=(
                    f"{count(filled, 'page')} had no usable reading, so {model}'s reading "
                    f"became their text and was scanned. A vision model's transcription is "
                    f"a judgement, not a text layer: nothing checked it against another reader."
                ),
                affected=affected,
                severity="important",
            )
        )

    failed, affected = _pages_with(verified, "failed")
    if failed:
        limitations.append(
            Limitation(
                area="Vision calls that failed",
                statement=(
                    f"{model} raised on {count(failed, 'page')}, so those pages were not "
                    f"checked. They are missing from the comparison, not in agreement with it."
                ),
                affected=affected,
                severity="important",
            )
        )

    drawn, affected = _pages_with(verified, "not_rendered")
    if drawn:
        limitations.append(
            Limitation(
                area="Pages that could not be drawn",
                statement=(
                    f"{count(drawn, 'page')} could not be rendered as an image, so no vision "
                    f"model saw them. Only PDFs and image files on disk can be drawn."
                ),
                affected=affected,
            )
        )

    if run.verify_scope == "flagged":
        checked = sum(
            1
            for d in verified
            if d.verification
            for page in d.verification.pages
            if page.status != "not_rendered"
        )
        total = sum(d.verification.pages_total for d in verified if d.verification)
        if checked < total:
            limitations.append(
                Limitation(
                    area="Pages not read again",
                    statement=(
                        f"Only the pages routing flagged were read again: {checked} of "
                        f"{count(total, 'page')}. A page that measured fine and was read "
                        f"wrongly anyway was not checked. --verify-scope all reads every page."
                    ),
                )
            )

    unreadable = [
        f"{d.relative_path} p{number}"
        for d in verified
        if d.verification
        for number in d.verification.unreadable_pages
    ]
    if unreadable:
        limitations.append(
            Limitation(
                area="Pages with nothing on them to read",
                statement=(
                    f"{count(len(unreadable), 'page')} carried no text and no image, known "
                    f"before any model was called. Blank pages, or text drawn as vector "
                    f"shapes, which only a vision read recovers."
                ),
                affected=unreadable,
            )
        )

    unpriced = sorted(
        {
            page.cost.model or model
            for d in verified
            if d.verification
            for page in d.verification.pages
            if page.cost is not None and page.cost.basis == "unpriced"
        }
    )
    if unpriced:
        limitations.append(
            Limitation(
                area="Vision reads with no price",
                statement=(
                    f"No price is known for {', '.join(unpriced)}, so what the vision reads "
                    f"cost is not stated. Return usd or token counts from the model, or add "
                    f"it to pricing.yaml."
                ),
            )
        )

    return limitations


def _imported_prices(documents: list[DocumentReport]) -> list[Limitation]:
    """Where the prices come from, and as of when: said once, for every model."""
    limitations: list[Limitation] = []

    priced = next((d.cost.models for d in documents if d.cost), [])
    taken = next((m.imported_on for m in priced if m.imported_on), None)
    if taken is not None:
        limitations.append(
            Limitation(
                area="Price provenance",
                statement=(
                    f"Prices are as of {taken.isoformat()}, from the price table complydoc "
                    f"carries, refreshed each week from models.dev and litellm. A provider can "
                    f"change a price between refreshes."
                ),
                # A caveat on a cost estimate, not on what the documents hold: it
                # sat among the important limitations of every run, beside unread
                # pages and unscanned categories, and drowned them out.
                severity="info",
            )
        )

    return limitations


def _price_provenance(staleness: list[StalenessWarning], config: Config) -> list[Limitation]:
    """Prices that are stale, and models carrying no price at all."""
    limitations: list[Limitation] = []

    for warning in staleness:
        limitations.append(
            Limitation(
                area="Price provenance",
                statement=warning.message,
                severity="important",
            )
        )

    disabled = [m.id for m in config.pricing.models if not m.enabled]
    if disabled:
        limitations.append(
            Limitation(
                area="Models not costed",
                statement=(
                    f"{len(disabled)} model entr(y/ies) in pricing.yaml carry no price and "
                    f"are switched off, so no cost was computed for them. complydoc does not "
                    f"invent prices; fill them in and set last_verified to include them."
                ),
                affected=sorted(disabled),
            )
        )

    return limitations


def _token_counting(documents: list[DocumentReport]) -> list[Limitation]:
    """Where a token count is an estimate rather than a count."""
    limitations: list[Limitation] = []

    fidelities: dict[str, list[str]] = defaultdict(list)
    for document in documents:
        if not document.cost:
            continue
        for model in document.cost.models:
            if model.text_token_fidelity != "exact" and model.text_token_note:
                fidelities[model.text_token_note].append(model.display_name)
    for note, models in fidelities.items():
        limitations.append(
            Limitation(
                area="Token counting",
                statement=note,
                affected=sorted(set(models)),
            )
        )

    return limitations


def _cost_scope(run: RunMetadata, config: Config) -> list[Limitation]:
    """What a cost figure does not cover."""
    limitations: list[Limitation] = []

    if run.components_run and "cost" in run.components_run:
        limitations.append(
            Limitation(
                area="Cost scope",
                statement=(
                    "Only input cost is estimated. Output cost depends on the prompt, so "
                    "the real bill will be higher."
                ),
            )
        )
        if config.pricing.currency.report_in.upper() == "USD":
            limitations.append(
                Limitation(
                    area="Currency",
                    statement=(
                        "Costs are shown in US dollars, the currency the providers publish "
                        "in. No verified exchange rate is configured, so no conversion to "
                        "sterling was applied."
                    ),
                )
            )

    return limitations


def _volume_extrapolation(run: RunMetadata, documents: list[DocumentReport]) -> list[Limitation]:
    """Monthly and annual figures rest on this run being typical."""
    limitations: list[Limitation] = []

    if run.monthly_volume:
        limitations.append(
            Limitation(
                area="Volume extrapolation",
                statement=(
                    f"Monthly and annual figures assume the {count(len(documents), 'document')} "
                    f"audited here are representative of the {run.monthly_volume:,} you "
                    f"process each month. If this sample is unusual, so is the projection."
                ),
                severity="important",
            )
        )

    return limitations


def ignore_limitations(summary: IgnoreSummary | None, ignored: int) -> list[Limitation]:
    """What an ignore file set aside, and which of its entries no longer do anything.

    Said every time, because a count with findings taken out of it reads the
    same as a count without them.
    """
    if summary is None:
        return []
    name = Path(summary.file).name
    notes: list[Limitation] = []
    if ignored:
        notes.append(
            Limitation(
                area="Ignored findings",
                statement=(
                    f"{count(ignored, 'finding')} {plural(ignored, 'was', 'were')} set aside "
                    f"by {name}, each with a reason, and left out of every count and "
                    f"rule in this report. They are listed under each document's ignored "
                    f"findings."
                ),
            )
        )
    if summary.expired:
        notes.append(
            Limitation(
                area="Expired ignores",
                statement=(
                    f"{count(len(summary.expired), 'entry', 'entries')} in {name} passed "
                    f"{plural(len(summary.expired), 'its', 'their')} end date, so what "
                    f"{plural(len(summary.expired), 'it', 'they')} set aside is counted "
                    f"again. Look at it again, then renew or remove "
                    f"{plural(len(summary.expired), 'the entry', 'each entry')}."
                ),
                affected=[f"{rule.finding} (until {rule.until})" for rule in summary.expired],
                severity="important",
            )
        )
    if summary.unused:
        notes.append(
            Limitation(
                area="Ignores that matched nothing",
                statement=(
                    f"{count(len(summary.unused), 'entry', 'entries')} in {name} "
                    f"matched no finding in this run. The document may have changed, or the "
                    f"entry may belong to another folder."
                ),
                affected=[rule.what or rule.finding for rule in summary.unused],
            )
        )
    return notes


def category_limitations(summary: CategorySummary | None) -> list[Limitation]:
    """What a run does not report because its categories file said not to.

    A category switched off shows nothing, which reads the same as a clean one unless
    the report says so. A name the file gave that is no category
    changed nothing, and is said, so that a typo is not taken for a setting.
    """
    if summary is None:
        return []
    notes: list[Limitation] = []
    off = [c.label for c in summary.changes if not c.enabled and c.shipped_enabled]
    if off:
        notes.append(
            Limitation(
                area="Categories switched off",
                statement=(
                    f"{', '.join(off)} {plural(len(off), 'was', 'were')} switched off in "
                    f"{summary.file}, so nothing of {plural(len(off), 'it', 'them')} is "
                    f"reported or counted. No conclusion about "
                    f"{plural(len(off), 'this category', 'these categories')} can be drawn from "
                    f"this report. {plural(len(off), 'Its', 'Their')} values are still masked "
                    f"in the report's text."
                ),
                affected=off,
                severity="important",
            )
        )
    if summary.unknown:
        notes.append(
            Limitation(
                area="Categories the file names that do not exist",
                statement=(
                    f"{summary.file} names {', '.join(summary.unknown)}, which "
                    f"{plural(len(summary.unknown), 'is', 'are')} no identifier "
                    f"{plural(len(summary.unknown), 'category', 'categories')}, so "
                    f"{plural(len(summary.unknown), 'it', 'they')} changed nothing."
                ),
                severity="important",
            )
        )
    return notes


def concept_limitations(summary: ConceptSummary | None) -> list[Limitation]:
    """What a run could not say about your concepts.

    A concept meant for a judgement model on a run that asked none was found by
    its pattern alone, or, without one, not looked for at all; and a question
    the judge failed says nothing either way.
    """
    if summary is None:
        return []
    notes: list[Limitation] = []
    waiting = [c for c in summary.concepts if c.judge]
    if waiting and summary.judge is None:
        unfound = [c.label for c in waiting if not c.pattern]
        notes.append(
            Limitation(
                area="Concepts no model judged",
                statement=(
                    f"{count(len(waiting), 'concept')} {plural(len(waiting), 'is', 'are')} meant "
                    f"to be judged by a model, and this run asked none, so "
                    + (
                        f"{', '.join(unfound)}, with no pattern, "
                        f"{plural(len(unfound), 'was', 'were')} not looked for at all. "
                        if unfound
                        else "they were found by their patterns alone. "
                    )
                    + "Run with --judge-concepts jev to ask one, which sends page text to TypeSafe."
                ),
                affected=[c.label for c in waiting],
                severity="important" if unfound else "info",
            )
        )
    if summary.unjudged:
        notes.append(
            Limitation(
                area="Concept questions that failed",
                statement=(
                    f"{count(summary.unjudged, 'question')} to the {summary.judge} judge failed. "
                    f"A failed question says nothing either way, so a concept on those pages "
                    f"may be missing rather than absent."
                ),
                severity="important",
            )
        )
    return notes
