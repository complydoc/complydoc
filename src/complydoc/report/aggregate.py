"""Folder-level report aggregation and JSON serialisation helpers."""

from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from complydoc.cost.estimator import FolderCostEstimate
from complydoc.ingest import ocr as ocr_module
from complydoc.ingest.base import SkipRecord
from complydoc.readiness.base import SignalStatus

if TYPE_CHECKING:
    from complydoc.report.models import Aggregate, DocumentReport

__all__ = ["build_aggregate", "to_jsonable"]


@dataclass(frozen=True, slots=True)
class _ReadinessTally:
    """How the signals came out across the folder, and the scores they produced."""

    distribution: dict[str, dict[str, int]]
    scores: list[float]
    bands: Counter[str]


@dataclass(frozen=True, slots=True)
class _SensitiveTally:
    """What the identifier scan found across the folder, and what it could not look at."""

    unreadable_pages: int
    by_category: Counter[str]
    by_severity: Counter[str]
    not_scanned: dict[str, str]
    documents_with_data: int


@dataclass(frozen=True, slots=True)
class _ContentTally:
    """Hidden and instruction-like passages across the folder."""

    matrix: dict[str, dict[str, int]]
    total: int
    high: int
    documents_with_findings: int
    documents_unchecked: int


def _tally_readiness(documents: list[DocumentReport]) -> _ReadinessTally:
    distribution: dict[str, dict[str, int]] = {}
    scores: list[float] = []
    bands: Counter[str] = Counter()

    for document in documents:
        if document.readiness is None:
            continue
        for signal in document.readiness.signals:
            bucket = distribution.setdefault(
                signal.id,
                {"good": 0, "fair": 0, "poor": 0, "not_applicable": 0, "error": 0},
            )
            if signal.status is SignalStatus.ERROR:
                bucket["error"] += 1
            elif signal.status is SignalStatus.NOT_APPLICABLE:
                bucket["not_applicable"] += 1
            elif signal.rating:
                bucket[signal.rating] += 1
        if document.readiness.score is not None:
            scores.append(document.readiness.score.value)
            bands[document.readiness.score.label] += 1

    return _ReadinessTally(distribution, scores, bands)


def _tally_sensitive(documents: list[DocumentReport]) -> _SensitiveTally:
    unreadable = 0
    by_category: Counter[str] = Counter()
    by_severity: Counter[str] = Counter()
    not_scanned: dict[str, str] = {}
    with_data = 0

    for document in documents:
        if document.sensitive is None:
            continue
        unreadable += len(document.sensitive.unreadable_pages)
        by_category.update(document.sensitive.counts_by_category)
        by_severity.update(document.sensitive.counts_by_severity)
        if document.sensitive.total:
            with_data += 1
        # The first reason given for a category: they are the same reason on
        # every document, because it is the run that could not scan it.
        for entry in document.sensitive.unscanned_categories:
            not_scanned.setdefault(entry.category, entry.reason)

    return _SensitiveTally(unreadable, by_category, by_severity, not_scanned, with_data)


def _tally_content(documents: list[DocumentReport]) -> _ContentTally:
    matrix: dict[str, dict[str, int]] = {}
    total = high = with_findings = unchecked = 0

    for document in documents:
        for finding in document.content_findings:
            row = matrix.setdefault(finding.instruction, {})
            row[finding.visibility] = row.get(finding.visibility, 0) + 1
            total += 1
            high += finding.severity == "high"
        with_findings += bool(document.content_findings)
        unchecked += document.visibility_checked is False

    return _ContentTally(matrix, total, high, with_findings, unchecked)


def build_aggregate(
    documents: list[DocumentReport],
    skipped: list[SkipRecord],
    cost: FolderCostEstimate | None,
) -> Aggregate:
    formats: Counter[str] = Counter(d.format.value for d in documents)
    pages = sum(d.page_count for d in documents)
    readiness = _tally_readiness(documents)
    sensitive = _tally_sensitive(documents)
    content = _tally_content(documents)

    timings = [d.timing for d in documents if d.timing]
    measured_seconds = sum(t.total_seconds for t in timings)
    ocr_pages, ocr_seconds = ocr_module.stats()

    from complydoc.report.models import Aggregate

    aggregate = Aggregate(
        documents_audited=len(documents),
        documents_skipped=len(skipped),
        pages_total=pages,
        pages_unreadable=sensitive.unreadable_pages,
        formats=dict(formats),
        signal_distribution=readiness.distribution,
        readiness_bands=dict(readiness.bands),
        mean_readiness_score=(
            round(sum(readiness.scores) / len(readiness.scores), 1) if readiness.scores else None
        ),
        sensitive_by_category=dict(sensitive.by_category),
        sensitive_by_severity=dict(sensitive.by_severity),
        sensitive_total=int(sum(sensitive.by_category.values())),
        documents_with_sensitive_data=sensitive.documents_with_data,
        categories_not_scanned=sensitive.not_scanned,
        content_matrix=content.matrix,
        content_findings_total=content.total,
        content_findings_high=content.high,
        documents_with_content_findings=content.documents_with_findings,
        documents_visibility_unchecked=content.documents_unchecked,
        ignored_total=sum(len(d.ignored) for d in documents),
        total_seconds=round(measured_seconds, 3),
        seconds_per_document=(round(measured_seconds / len(timings), 3) if timings else None),
        seconds_per_page=round(measured_seconds / pages, 3) if pages else None,
        ocr_pages=ocr_pages,
        ocr_seconds=ocr_seconds,
        ocr_pages_per_second=(round(ocr_pages / ocr_seconds, 2) if ocr_seconds > 0 else None),
        hours_per_1000_documents=(
            round(measured_seconds / len(timings) * 1000 / 3600, 2) if timings else None
        ),
        read_seconds=round(sum(t.read_seconds for t in timings), 3),
        analyse_seconds=round(sum(t.analyse_seconds for t in timings), 3),
        scan_seconds=round(sum(t.scan_seconds for t in timings), 3),
        projected_seconds=(
            {
                str(size): round(measured_seconds / len(timings) * size, 1)
                for size in (100, 1_000, 10_000, 100_000)
            }
            if timings
            else {}
        ),
    )

    if cost is not None:
        resolution = cost.headline_resolution
        aggregate.currency = cost.currency
        aggregate.total_text_path_usd = cost.total_text_path_usd()
        aggregate.total_vision_path_usd = cost.total_vision_path_usd(resolution)
        if cost.volume is not None:
            aggregate.monthly_text_usd = cost.volume.monthly_text_usd
            aggregate.monthly_vision_usd = cost.volume.monthly_vision_usd
            aggregate.annual_text_usd = cost.volume.annual_text_usd
            aggregate.annual_vision_usd = cost.volume.annual_vision_usd

    return aggregate


def to_jsonable(value: Any) -> Any:
    """Convert the report tree into something json.dump can write."""
    import dataclasses
    import enum

    from pydantic import BaseModel

    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_jsonable(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, enum.Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dt.date | dt.datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [to_jsonable(v) for v in value]
    return value
