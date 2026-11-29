"""Summary, identifier-diff, format-breakdown, and limitation builders for `compare_loaders`."""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from complydoc.config.schema import Config, ParserPricing
from complydoc.loaders.formats import FORMAT_LABELS, format_of, suffix_formats
from complydoc.loaders.inspection import Inspection
from complydoc.loaders.parsers import LoaderSpec
from complydoc.loaders.verdict import (
    LoaderVerdict,
    recommend_rows,
)
from complydoc.report.models import (
    AuditReport,
    DocumentReport,
    FactCheck,
    FormatComparison,
    FormatLoaderRow,
    IdentifierDifference,
    Limitation,
    LoaderComparison,
    LoaderSummary,
)
from complydoc.sensitive.base import SEVERITY_WEIGHT
from complydoc.utils.text import count

__all__ = [
    "_comparison_limitations",
    "_for_loaders_meant_for",
    "_format_comparisons",
    "_identifier_differences",
    "_parser_price",
    "_price_limitations",
    "_summary",
    "_uneven_documents",
    "_uneven_keys",
]


def _parser_price(spec: LoaderSpec | None, settings: Config) -> ParserPricing | None:
    if spec is None or spec.price_key is None:
        return None
    return settings.pricing.parsers.get(spec.price_key)


def _identifier_differences(
    inspections: list[Inspection],
    by_path: list[dict[str, DocumentReport]],
    reveal: bool,
) -> list[IdentifierDifference]:
    """Identifiers some loaders returned for a document and others did not.

    Only loaders that returned the document are compared on it; a document a
    loader did not return at all is reported separately.
    """
    paths = list(dict.fromkeys(path for entries in by_path for path in entries))
    differences: list[IdentifierDifference] = []

    for path in paths:
        present = [
            (inspection.loader.name, entries[path])
            for inspection, entries in zip(inspections, by_path, strict=True)
            if path in entries
        ]
        if len(present) < 2:
            continue

        found: dict[tuple[str, str, str], list[str]] = {}
        example: dict[tuple[str, str, str], Any] = {}
        keys: dict[tuple[str, str, str], set[str]] = {}
        for name, entry in present:
            here: set[tuple[str, str, str]] = set()
            for match in entry.sensitive.matches if entry.sensitive else []:
                identity = ("text", match.category, match.masked)
                here.add(identity)
                example.setdefault(identity, match)
            for finding in entry.metadata_findings:
                identity = ("metadata", finding.category, finding.masked)
                here.add(identity)
                example.setdefault(identity, finding)
                keys.setdefault(identity, set()).add(finding.key)
            for identity in here:
                found.setdefault(identity, []).append(name)

        names = [name for name, _entry in present]
        document = present[0][1].relative_path
        for identity, found_by in found.items():
            if len(found_by) == len(names):
                continue
            item = example[identity]
            differences.append(
                IdentifierDifference(
                    document=document,
                    category=item.category,
                    label=item.label,
                    severity=item.severity,
                    evidence=item.evidence,
                    value=item.revealed if reveal and item.revealed else item.masked,
                    location=identity[0],
                    keys=sorted(keys.get(identity, set())),
                    found_by=found_by,
                    missed_by=[name for name in names if name not in found_by],
                )
            )

    differences.sort(key=lambda d: (-SEVERITY_WEIGHT.get(d.severity, 0), d.document, d.label))
    return differences


def _uneven_keys(inspections: list[Inspection]) -> dict[str, list[str]]:
    """Metadata keys some loaders returned and others did not, ignoring case.

    PyPDF writes `author` where PDFPlumber writes `Author`. A key
    spelled differently is shown under every spelling, joined by a slash.
    Keys are compared file type by file type, between the loaders that returned
    documents of that type.
    """
    spellings: dict[str, list[str]] = {}
    for inspection in inspections:
        for key in inspection.loader.metadata_keys:
            seen = spellings.setdefault(key.casefold(), [])
            if key not in seen:
                seen.append(key)

    uneven: dict[str, list[str]] = {}
    formats = {format_of(path) for i in inspections for path in i.metadata_keys}
    for document_format in sorted(formats):
        returned = {
            i.loader.name: {
                key.casefold()
                for path, keys in i.metadata_keys.items()
                if format_of(path) == document_format
                for key in keys
            }
            for i in inspections
            if any(format_of(path) == document_format for path in i.metadata_keys)
        }
        if len(returned) < 2:
            continue
        for folded in sorted(set().union(*returned.values())):
            if all(folded in keys for keys in returned.values()):
                continue
            names = uneven.setdefault(folded, [])
            names.extend(n for n, keys in returned.items() if folded in keys and n not in names)
    order = [i.loader.name for i in inspections]
    return {
        " / ".join(spellings[folded]): sorted(uneven[folded], key=order.index)
        for folded in sorted(uneven)
    }


def _uneven_documents(
    inspections: list[Inspection], by_path: list[dict[str, DocumentReport]]
) -> dict[str, list[str]]:
    paths = list(dict.fromkeys(path for entries in by_path for path in entries))
    uneven: dict[str, list[str]] = {}
    for path in paths:
        holders = [
            (inspection.loader.name, entries[path])
            for inspection, entries in zip(inspections, by_path, strict=True)
            if path in entries
        ]
        meant_for = [i for i in inspections if _covers(i.loader.formats, format_of(path))]
        if len(holders) < len(meant_for):
            uneven[holders[0][1].relative_path] = [name for name, _entry in holders]
    return uneven


def _summary(
    report: AuditReport,
    inspection: Inspection,
    characters: int,
    fact_checks: list[FactCheck] | None,
    price: ParserPricing | None,
    returned: set[str],
) -> LoaderSummary:
    # The baseline's report also holds the documents it took from other loaders.
    entries = [entry for entry in report.documents if str(entry.path) in returned]
    loader = inspection.loader
    pages = sum(entry.page_count for entry in entries)
    return LoaderSummary(
        name=loader.name,
        documents=len(entries),
        pages=pages,
        characters=characters,
        seconds=loader.seconds,
        network_allowed=loader.network_allowed,
        network_attempts=list(loader.network_attempts),
        error=loader.error,
        metadata_keys=list(loader.metadata_keys),
        identifiers_in_text=sum(len(e.sensitive.matches) for e in entries if e.sensitive),
        identifiers_in_metadata=sum(len(e.metadata_findings) for e in entries),
        documents_with_paths=sum(1 for e in entries if e.path_exposures),
        readiness_score=report.aggregate.mean_readiness_score if report.aggregate else None,
        global_score=report.overall.score if report.overall else None,
        text_path_usd=report.aggregate.total_text_path_usd if report.aggregate else None,
        failures=dict(loader.failures),
        cached_files=loader.cached_files,
        tags=list(loader.tags),
        skipped=list(loader.skipped),
        formats=list(loader.formats) if loader.formats is not None else None,
        facts_found=(
            sum(1 for check in fact_checks if check.found.get(loader.name))
            if fact_checks is not None
            else None
        ),
        parser_usd=(
            round(pages * price.usd_per_1000_pages / 1000, 4)
            if price is not None and price.usd_per_1000_pages is not None
            else None
        ),
    )


def _comparison_limitations(
    comparison: LoaderComparison,
    report: AuditReport,
    other_reports: dict[str, AuditReport],
) -> list[Limitation]:
    others = ", ".join(other_reports)
    limitations = [
        Limitation(
            area="Loaders",
            statement=(
                f"Findings, scores and cost are built from {comparison.baseline}, the first "
                f"loader given. {others} ran on the same input and are compared against it."
            ),
            severity="info",
        )
    ]

    significant = [d for d in comparison.identifier_differences if d.significant]
    if significant:
        limitations.append(
            Limitation(
                area="Loaders",
                statement=(
                    f"{count(len(significant), 'identifier')} turned up in the output of some "
                    f"loaders and not others. Text a loader drops cannot be found by a scan "
                    f"that runs on its output."
                ),
                affected=sorted({d.document for d in significant}),
                severity="important",
            )
        )

    missing = [
        (
            row.name,
            sum(
                1
                for check in comparison.facts
                if row.name in check.found and not check.found[row.name]
            ),
        )
        for row in comparison.loaders
    ]
    missing = [(name, number) for name, number in missing if number]
    if missing:
        listed = ", ".join(f"{name} ({count(number, 'fact')})" for name, number in missing)
        limitations.append(
            Limitation(
                area="Loaders",
                statement=f"Expected facts were not found in the text of {listed}.",
                affected=sorted(
                    {check.fact for check in comparison.facts if None in check.found.values()}
                ),
                severity="important",
            )
        )

    if comparison.documents:
        limitations.append(
            Limitation(
                area="Loaders",
                statement="The loaders did not all return the same documents.",
                affected=sorted(comparison.documents),
                severity="important",
            )
        )

    # Network attempts, failures and metadata findings from the other loaders
    # would otherwise appear nowhere; the baseline's are already in the report.
    stated = {limitation.statement for limitation in report.limitations}
    for other in other_reports.values():
        for limitation in other.limitations:
            if (
                limitation.severity == "important"
                and limitation.area in {"Loader", "Metadata"}
                and limitation.statement not in stated
            ):
                stated.add(limitation.statement)
                limitations.append(limitation)
    return limitations


def _price_limitations(specs: dict[str, LoaderSpec], settings: Config) -> list[Limitation]:
    limitations: list[Limitation] = []
    for name, spec in specs.items():
        price = _parser_price(spec, settings)
        if spec.price_key is not None and price is None:
            statement = (
                f"No price is configured for {name}; add {spec.price_key} under parsers in "
                f"pricing.yaml to estimate its cost."
            )
        elif price is not None and price.usd_per_1000_pages is None:
            statement = (
                f"{price.display_name} has no price configured, so its cost is not estimated."
            )
        elif price is not None and price.last_verified is None and price.usd_per_1000_pages:
            statement = (
                f"The {price.display_name} price of ${price.usd_per_1000_pages:,.2f} per 1,000 "
                f"pages has not been verified against the provider's pricing page."
            )
        else:
            continue
        limitations.append(Limitation(area="Parser prices", statement=statement, severity="info"))
    return limitations


def _covers(formats: Sequence[str] | None, document_format: str) -> bool:
    """Whether a loader meant for these extensions reads documents of this format."""
    if formats is None:
        return True
    known = suffix_formats()
    return any(known.get(suffix) == document_format for suffix in formats)


def _fact_format(check: FactCheck) -> str | None:
    """The file type a fact belongs to: its document's, or where a loader found it."""
    where = check.document or next((d for d in check.documents.values() if d), None)
    return format_of(where) if where else None


def _format_comparisons(
    inspections: list[Inspection],
    by_path: list[dict[str, DocumentReport]],
    documents: list[DocumentReport],
    files: list[Path] | None,
    seconds: list[dict[str, float] | None],
    fact_checks: list[FactCheck],
    with_facts: bool,
) -> list[FormatComparison]:
    """The comparison repeated for each file type, over the loaders meant for it."""
    paths: list[str] = [str(path) for path in files or []]
    for entries in by_path:
        paths.extend(entries)
    for inspection in inspections:
        paths.extend(inspection.loader.failures)
    groups: dict[str, list[str]] = {}
    for path in dict.fromkeys(paths):
        groups.setdefault(format_of(path), []).append(path)
    report_entries = {str(entry.path): entry for entry in documents}
    order = list(FORMAT_LABELS)

    comparisons: list[FormatComparison] = []
    for document_format in sorted(groups, key=order.index):
        here = groups[document_format]
        facts = [c for c in fact_checks if _fact_format(c) == document_format]
        rows: list[FormatLoaderRow] = []
        skipped_by: list[str] = []
        for inspection, entries, timing in zip(inspections, by_path, seconds, strict=True):
            loader = inspection.loader
            if not _covers(loader.formats, document_format):
                skipped_by.append(loader.name)
                continue
            returned = [entries[path] for path in here if path in entries]
            similarities = [
                reading.similarity
                for path in here
                if path in report_entries
                for reading in report_entries[path].extractions
                if reading.extractor == loader.name and reading.similarity is not None
            ]
            rows.append(
                FormatLoaderRow(
                    name=loader.name,
                    documents=len(returned),
                    pages=sum(entry.page_count for entry in returned),
                    characters=sum(
                        page.characters for entry in returned for page in entry.extracted_text
                    ),
                    seconds=(
                        round(sum(timing.get(path, 0.0) for path in here), 3)
                        if timing is not None
                        else None
                    ),
                    similarity=(
                        round(sum(similarities) / len(similarities), 4) if similarities else None
                    ),
                    failures={
                        path: reason
                        for path, reason in loader.failures.items()
                        if format_of(path) == document_format
                    },
                    facts_found=(
                        sum(1 for check in facts if check.found.get(loader.name))
                        if with_facts
                        else None
                    ),
                    error=loader.error,
                )
            )
        verdict = _format_verdict(
            FORMAT_LABELS.get(document_format, str(document_format)),
            rows,
            len(facts),
            [report_entries[p] for p in here if p in report_entries],
        )
        comparisons.append(
            FormatComparison(
                format=str(document_format),
                label=FORMAT_LABELS.get(document_format, str(document_format)),
                documents=len(here),
                loaders=rows,
                skipped_by=skipped_by,
                facts=len(facts),
                recommended=verdict.recommended,
                verdict=verdict.reason,
                ranked=verdict.ranked,
            )
        )
    return comparisons


def _format_verdict(
    label: str, rows: list[FormatLoaderRow], facts: int, documents: list[DocumentReport]
) -> LoaderVerdict:
    """The verdict for one file type, which may have one loader meant for it, or none."""
    if not rows:
        return LoaderVerdict(reason=f"none of the loaders is meant for {label} files")
    if len(rows) == 1:
        return LoaderVerdict(
            reason=f"{rows[0].name} is the only loader meant for {label} files",
            ranked=[rows[0].name],
        )
    return recommend_rows(rows, facts, documents)


def _for_loaders_meant_for(check: FactCheck, inspections: list[Inspection]) -> FactCheck:
    """The fact as checked by the loaders meant for its file type only.

    A fact in a PDF says nothing about a Word loader that was never given the PDF,
    so that loader is left out of the check rather than counted as missing it.
    """
    document_format = _fact_format(check)
    if document_format is None:
        return check
    meant = {i.loader.name for i in inspections if _covers(i.loader.formats, document_format)}
    if meant >= set(check.found):
        return check

    def only(values: dict[str, Any]) -> dict[str, Any]:
        return {name: value for name, value in values.items() if name in meant}

    return dataclasses.replace(
        check,
        found=only(check.found),
        scores=only(check.scores),
        pages=only(check.pages),
        documents=only(check.documents),
        nearest=only(check.nearest),
    )
