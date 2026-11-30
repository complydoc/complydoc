"""Several loaders on the same input, side by side.

    import complydoc as cd
    from langchain_pymupdf4llm import PyMuPDF4LLMLoader

    report = cd.compare_loaders(
        {"pymupdf4llm": PyMuPDF4LLMLoader, "docling": cd.parsers.docling()},
        paths="contract.pdf",
    )
    cd.write_json(report, ".complydoc/loaders.json")

Each loader is inspected exactly as `inspect_documents` would inspect it. The
first one given is the baseline: the report's findings, scores and cost are
built from its output, and every other loader is measured against it. A
document the first loader did not return, because it failed on the file or is
not meant for its type, is measured against the next loader that returned it.

Over a folder of several file types, each loader is given only the types it is
meant for (see `complydoc.loaders.formats`), and the comparison is repeated for
each type in `loader_comparison.formats`, with its own recommendation.

- Text: how closely each loader's text matches the baseline's, page by page,
  with the words that differ marked on the Documents page.
- Identifiers: which ones turned up in one loader's output and not another's,
  in text or in metadata. A loader's text is the input to everything after it,
  so an identifier one loader drops is one no later scan will find.
- Metadata keys, documents and network connections that differ.

Documents are matched across loaders by the file their metadata names. Pages
are matched by page number when both loaders return page numbers; otherwise
the whole document's text is compared.
"""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import os
import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from complydoc.audit.discovery import discover
from complydoc.audit.entry import reading_tokens, tokenizers_of
from complydoc.audit.run import COMPONENTS, vision_setup
from complydoc.config.loader import load_config
from complydoc.config.schema import Config, TokenizerSpec
from complydoc.cost.estimator import resolve_models
from complydoc.evals import find_evals_file, load_evals
from complydoc.extraction.extract import mask_matches
from complydoc.extraction.facts import FUZZY_THRESHOLD, Fact, as_facts, evaluate_facts
from complydoc.loaders.cache import LoaderCache
from complydoc.loaders.compare_summary import (
    _comparison_limitations,
    _for_loaders_meant_for,
    _format_comparisons,
    _identifier_differences,
    _parser_price,
    _price_limitations,
    _summary,
    _uneven_documents,
    _uneven_keys,
)
from complydoc.loaders.formats import (
    extensions,
    loader_formats,
)
from complydoc.loaders.inspection import (
    FolderSource,
    Inspection,
    common_root,
    finish_report,
    inspect_run,
    loader_name,
)
from complydoc.loaders.origin import loader_tags
from complydoc.loaders.parsers import LoaderSpec
from complydoc.loaders.verdict import (
    recommend,
    recommend_across_formats,
)
from complydoc.report.models import (
    AuditReport,
    DocumentReport,
    EvalSummary,
    ExtractorReading,
    LoaderComparison,
    PageText,
    ReadingCost,
)
from complydoc.report.quickwins import quick_wins
from complydoc.sensitive.base import SensitiveMatch
from complydoc.sensitive.masking import carried_matches, found_values
from complydoc.utils.text import MAX_WORDS, reading_similarity, same_words, words
from complydoc.verification.vision import VisionModel, register_vision_model

__all__ = ["compare_loaders"]


def compare_loaders(
    loaders: Mapping[str, Any] | Sequence[Any],
    *,
    config: Config | None = None,
    components: Sequence[str] = COMPONENTS,
    reveal: bool = False,
    extracted_text: bool = True,
    models: Sequence[str] | None = None,
    allow_network: bool = False,
    paths: str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None = None,
    facts: Iterable[Fact | str] | None = None,
    fact_threshold: float = FUZZY_THRESHOLD,
    cache_dir: str | os.PathLike[str] | None = None,
    verify_with: str | VisionModel | None = None,
    verify_scope: str = "flagged",
    formats: Mapping[str, Iterable[str]] | None = None,
    page_images: bool = False,
) -> AuditReport:
    """Run several loaders on the same input and report where their output differs.

    `loaders` maps a name to a loader, or is a sequence of loaders, each named
    after its class. Anything `inspect_documents` accepts as a source is
    accepted as a loader, including documents already loaded. The first is the
    baseline the report's findings are built from.

    The comparison is in `report.loader_comparison`. Each document's
    `extractions` lists every loader's reading of it, first the baseline's, and
    with `extracted_text` on, each page carries the other loaders' text in
    `readings`.

    `allow_network` applies to every loader. Each one's connections are
    recorded in its row of `report.loader_comparison.loaders`.

    With `paths`, a folder, a file or a list of files, each loader is a callable
    taking a file path, such as a loader class or a `complydoc.loaders.parsers` preset, and
    runs once per file. Files a loader raises on are recorded in its row.

    `formats` maps a loader's name to the file types it is meant for, as
    extensions (`.pdf`) or format names (`docx`), and it is given only those
    files. Parser presets and well-known loader classes, such as `PyPDFLoader`,
    already know theirs; any other loader is given every file.

    `cache_dir` stores each loader's output per file when `paths` is given, so a later
    run does not parse unchanged files again; see `complydoc.loaders.cache`.

    `facts` are passages the documents are expected to contain. Each is checked
    against every loader's text; see `complydoc.extraction.facts`.

    `verify_with` reads the baseline's pages again with a vision model of the
    caller's, as `full_audit` does, rendered from the files the loaders read.
    The vision reading joins each page's `readings`, so it can be put beside any
    loader's, with what each one cost.

    `page_images`, with `paths`, puts a picture of each page of every file read beside
    its text, rendered by complydoc from the file, with the identifiers found on the page
    blacked out, as `full_audit(page_images=True)` does. A page with one that cannot be
    placed has no picture; with `reveal`, the pictures are as the pages are.
    """
    named = _named(loaders)
    if len(named) < 2:
        raise ValueError(
            "compare_loaders needs at least two loaders; use inspect_documents for one"
        )

    settings = config or load_config()
    files = _files(paths) if paths is not None else None
    if cache_dir is not None and files is None:
        raise TypeError("cache_dir caches output per file, so it needs paths=")
    if formats is not None:
        if files is None:
            raise TypeError("formats chooses the files each loader is given, so it needs paths=")
        unknown = sorted(set(formats) - {name for name, _value in named})
        if unknown:
            raise ValueError(f"formats names loaders that are not compared: {', '.join(unknown)}")
    cache = LoaderCache(cache_dir) if cache_dir is not None else None
    sources = [
        _source(name, value, files, cache, _loader_extensions(name, value, formats))
        for name, value in named
    ]
    networks = [_network(name, value, allow_network) for name, value in named]
    # Facts not given are the folder's own: what its evals file says a reading must hold.
    evals_file = _evals_file(paths, files) if facts is None else None
    fact_list = load_evals(evals_file).as_facts() if evals_file else as_facts(facts or ())
    specs = {name: value for name, value in named if isinstance(value, LoaderSpec)}
    # Every loader's paths relative to one folder, the one the compared files share.
    shared_root = common_root([file.resolve() for file in files]) if files else None
    started = time.monotonic()
    vision_setup(verify_with, verify_scope)
    try:
        inspections = [
            inspect_run(
                source,
                name=name,
                config=settings,
                components=components,
                reveal=reveal,
                # The comparison is made from the text, so it is always kept while
                # comparing and dropped afterwards if the caller did not ask for it.
                extracted_text=True,
                models=models,
                allow_network=network,
                # The baseline's pages only: each is read once, and every loader's
                # reading of it can be set beside that one.
                verify=verify_with is not None and index == 0,
                verify_scope=verify_scope,
                root=shared_root,
            )
            for index, ((name, _value), source, network) in enumerate(
                zip(named, sources, networks, strict=True)
            )
        ]
    finally:
        if verify_with is not None:
            register_vision_model(None)
    baseline, others = inspections[0], inspections[1:]
    by_path = [{str(entry.path): entry for entry in i.entries} for i in inspections]
    characters = {
        i.loader.name: sum(p.characters for e in i.entries for p in e.extracted_text)
        for i in inspections
    }
    seconds = [source.seconds if isinstance(source, FolderSource) else None for source in sources]

    owners = _take_unreturned_documents(baseline, by_path, files)
    for entry in baseline.entries:
        owner = owners[str(entry.path)]
        entry.extractions = _readings(
            entry,
            inspections[owner],
            [
                (inspection, entries, seconds[index])
                for index, (inspection, entries) in enumerate(
                    zip(inspections, by_path, strict=True)
                )
                if index != owner
            ],
            seconds[owner],
        )
    _price_readings(
        baseline.entries,
        {
            name: _loader_cost(specs.get(name), network, settings)
            for (name, _value), network in zip(named, networks, strict=True)
        },
        tokenizers_of(resolve_models(settings.pricing, models) if "cost" in components else None),
    )
    differences = _identifier_differences(inspections, by_path, reveal)
    # Each loader's own documents: the baseline's entries now hold borrowed ones too.
    fact_checks = [
        _for_loaders_meant_for(check, inspections)
        for check in evaluate_facts(
            {
                i.loader.name: list(entries.values())
                for i, entries in zip(inspections, by_path, strict=True)
            },
            fact_list,
            fact_threshold,
        )
    ]

    if page_images:
        if files is None:
            raise TypeError("page_images renders the files the loaders read, so it needs paths=")
        _attach_pictures(baseline.entries, settings, reveal)
    if not extracted_text:
        for entry in baseline.entries:
            entry.extracted_text = []
    baseline.run = dataclasses.replace(
        baseline.run,
        finished_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        duration_seconds=round(time.monotonic() - started, 3),
        extracted_text_used=extracted_text,
        compare_extractors=[i.loader.name for i in others],
        page_images_used=page_images,
    )

    other_reports = {i.loader.name: finish_report(i) for i in others}
    report = finish_report(baseline)
    reports = {baseline.loader.name: report, **other_reports}

    comparison = LoaderComparison(
        baseline=baseline.loader.name,
        loaders=[
            _summary(
                reports[i.loader.name],
                i,
                characters[i.loader.name],
                fact_checks if fact_list else None,
                _parser_price(specs.get(i.loader.name), settings),
                set(entries),
            )
            for i, entries in zip(inspections, by_path, strict=True)
        ],
        identifier_differences=differences,
        metadata_keys=_uneven_keys(inspections),
        documents=_uneven_documents(inspections, by_path),
        facts=fact_checks,
        baselines={
            entry.relative_path: inspections[owners[str(entry.path)]].loader.name
            for entry in report.documents
            if owners.get(str(entry.path), 0) != 0
        },
    )
    by_format = _format_comparisons(
        inspections, by_path, report.documents, files, seconds, fact_checks, bool(fact_list)
    )
    verdict = recommend_across_formats(recommend(comparison, report.documents), by_format)
    comparison = dataclasses.replace(
        comparison,
        recommended=verdict.recommended,
        verdict=verdict.reason,
        ranked=verdict.ranked,
        formats=by_format,
    )
    report.loader_comparison = comparison
    if evals_file is not None:
        report.evals = EvalSummary(
            str(evals_file), [i.loader.name for i in inspections], fact_checks
        )
    report.limitations[:0] = [
        *_comparison_limitations(comparison, report, other_reports),
        *_price_limitations(specs, settings),
    ]
    report.quick_wins = quick_wins(report)
    return report


def _evals_file(
    paths: str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None,
    files: list[Path] | None,
) -> Path | None:
    """The evals file of the folder compared: the one named, else the one the files share."""
    if isinstance(paths, str | os.PathLike) and Path(paths).expanduser().is_dir():
        return find_evals_file(Path(paths).expanduser().resolve())
    root = common_root([file.resolve() for file in files]) if files else None
    return find_evals_file(root) if root is not None else None


def _attach_pictures(entries: list[DocumentReport], settings: Config, reveal: bool) -> None:
    """A picture of each page of every file, rendered by complydoc's own reader.

    The loaders' output carries no page geometry, so the pages are opened again here. The
    identifiers are not marked on them: they were found in the loaders' text, and where
    that text sits on the page is known only to the reader that placed it. They are
    blacked out, though: complydoc's reader is scanned for them itself, since a picture
    beside masked text must not show what the text hides.
    """
    from complydoc.ingest.base import IngestOptions, LoaderError
    from complydoc.ingest.registry import load_document
    from complydoc.report.preview import build_previews
    from complydoc.sensitive.scanner import scan

    options = IngestOptions(ocr=False, render_all_pages=True, max_render_pages=50)
    for entry in entries:
        path = Path(entry.path)
        if not path.is_file():
            continue
        try:
            document = load_document(path, options)
        except (LoaderError, OSError, ValueError):
            continue
        cover = scan(document, settings.sensitive, reveal)
        entry.previews = build_previews(document, None, page_images=True, cover=cover)


def _named(loaders: Mapping[str, Any] | Sequence[Any]) -> list[tuple[str, Any]]:
    if isinstance(loaders, Mapping):
        return [(str(name), source) for name, source in loaders.items()]
    if isinstance(loaders, (str, bytes)) or not isinstance(loaders, Sequence):
        raise TypeError("compare_loaders takes a mapping of names to loaders, or a list of loaders")
    seen: Counter[str] = Counter()
    named: list[tuple[str, Any]] = []
    for source in loaders:
        base = source.name if isinstance(source, LoaderSpec) else loader_name(source)
        seen[base] += 1
        named.append((base if seen[base] == 1 else f"{base} ({seen[base]})", source))
    return named


def _files(paths: str | os.PathLike[str] | Sequence[str | os.PathLike[str]]) -> list[Path]:
    if isinstance(paths, (str, os.PathLike)):
        # Resolved, so documents are named from the folder they share however the paths
        # were written, and as `complydoc chunks` names the same files.
        root = Path(paths).expanduser().resolve()
        if not root.exists():
            raise FileNotFoundError(f"no such file or folder: {root}")
        files, _skipped = discover(root)
    else:
        files = [Path(path).expanduser().resolve() for path in paths]
    if not files:
        raise ValueError("paths contains no documents to load")
    return files


def _loader_extensions(
    name: str, value: Any, formats: Mapping[str, Iterable[str]] | None
) -> tuple[str, ...] | None:
    """The extensions a loader is given: the caller's, else what the loader is known for."""
    if formats is not None and name in formats:
        chosen = extensions(formats[name])
        if not chosen:
            raise ValueError(f"formats for {name} names no file type")
        return chosen
    return loader_formats(value)


def _source(
    name: str,
    value: Any,
    files: list[Path] | None,
    cache: LoaderCache | None,
    formats: tuple[str, ...] | None = None,
) -> Any:
    """The loader to run: the value itself, or its factory run over `files`."""
    if files is None:
        if isinstance(value, LoaderSpec):
            raise TypeError(
                f"{name} is a parser preset, which loads one file at a time; pass paths="
            )
        return value
    factory = value.factory if isinstance(value, LoaderSpec) else value
    if not callable(factory):
        raise TypeError(f"with paths, {name} must be a callable taking a file path")
    return FolderSource(
        factory, files, name=name, cache=cache, tags=loader_tags(value), formats=formats
    )


def _network(name: str, value: Any, allow_network: bool) -> bool:
    if not isinstance(value, LoaderSpec):
        return allow_network
    if value.network and not allow_network:
        raise ValueError(
            f"{name} sends documents to a hosted service; pass allow_network=True to run it"
        )
    return value.network


def _loader_cost(spec: LoaderSpec | None, network: bool, settings: Config) -> ReadingCost:
    """What one page read by this loader costs.

    A parser preset with a price in `pricing.yaml` is its per-page price. A
    loader let onto the network is a hosted service whose price nothing here
    knows. Anything else ran on this machine.
    """
    price = _parser_price(spec, settings)
    if price is not None and price.usd_per_1000_pages is not None:
        return ReadingCost(
            round(price.usd_per_1000_pages / 1000, 6), "estimated", price.display_name
        )
    if network:
        return ReadingCost(None, "unpriced")
    return ReadingCost(0.0, "local")


def _price_readings(
    entries: list[DocumentReport],
    costs: dict[str, ReadingCost],
    tokenizers: dict[str, TokenizerSpec],
) -> None:
    """Attach each loader's per-page cost and token counts to the baseline's pages."""
    for entry in entries:
        for page in entry.extracted_text:
            for name, cost in costs.items():
                if name in page.readings or name == page.kept:
                    page.costs[name] = cost
                if name in page.readings and name not in page.tokens:
                    counted = reading_tokens(page.readings[name], tokenizers)
                    if counted:
                        page.tokens[name] = counted


def _pages(entry: DocumentReport) -> dict[int, str]:
    return {page.number: page.text for page in entry.extracted_text}


def _masked_pages(entry: DocumentReport) -> dict[int, str] | None:
    """Each page with every value covered, which a revealing run keeps beside the values."""
    if any(page.masked_text is None for page in entry.extracted_text):
        return None
    return {page.number: page.masked_text or "" for page in entry.extracted_text}


def _add_reading(page: PageText, name: str, text: str, masked: dict[int, str] | str | None) -> None:
    """`name`'s reading of `page`, and on a revealing run its masked copy beside it.

    Without the masked copy a viewer that opens a revealing report masked would show this
    reading's values in the clear, next to the baseline's covered ones.
    """
    page.readings[name] = text
    if page.masked_readings is not None:
        covered = masked.get(page.number, "") if isinstance(masked, dict) else masked
        page.masked_readings[name] = covered if covered is not None else ""


def _whole(pages: dict[int, str]) -> str:
    return "\n\n".join(pages[number] for number in sorted(pages))


def _take_unreturned_documents(
    baseline: Inspection,
    by_path: list[dict[str, DocumentReport]],
    files: list[Path] | None,
) -> dict[str, int]:
    """Give the report every document some loader returned, and say whose reading it is.

    The report is built from the first loader's entries. A document it did not
    return is taken, as a copy, from the first loader that did, and measured
    against that one. Returns each document's path with the index of its loader.
    """
    owners: dict[str, int] = {}
    for index, entries in enumerate(by_path):
        for path in entries:
            owners.setdefault(path, index)
    borrowed = [copy.deepcopy(by_path[index][path]) for path, index in owners.items() if index != 0]
    if borrowed:
        baseline.entries.extend(borrowed)
        order = {str(path): position for position, path in enumerate(files or [])}
        baseline.entries.sort(key=lambda e: order.get(str(e.path), len(order)))
    return owners


def _readings(
    entry: DocumentReport,
    baseline: Inspection,
    others: list[tuple[Inspection, dict[str, DocumentReport], dict[str, float] | None]],
    seconds: dict[str, float] | None = None,
) -> list[ExtractorReading]:
    """Every loader's reading of one document, the baseline's first.

    `baseline` is the loader the document is measured against, and `seconds` its
    loading time per file, when it ran over files.
    """
    own = _pages(entry)
    readings = [_reading(baseline.loader.name, entry, 1.0, False, _file_seconds(seconds, entry))]
    found = _found(entry, baseline.page_text.get(str(entry.path)) or own)
    for inspection, entries, their_seconds in others:
        other = entries.get(str(entry.path))
        if other is None:
            continue
        name = inspection.loader.name
        theirs = _pages(other)
        theirs_masked = _masked_pages(other)
        # Measured on what each loader returned, and shown as the report masks it.
        own_raw = baseline.page_text.get(str(entry.path)) or own
        theirs_raw = inspection.page_text.get(str(other.path)) or theirs
        if entry.page_count_known and other.page_count_known:
            similarity, reordered = _paged_similarity(own_raw, theirs_raw)
            for page in entry.extracted_text:
                _add_reading(page, name, theirs.get(page.number, ""), theirs_masked)
        else:
            # Without page numbers on both sides there is nothing to line pages
            # up by, so the document is compared as one run of text.
            left, right = words(_whole(own_raw)), words(_whole(theirs_raw))
            similarity = reading_similarity(left[:MAX_WORDS], right[:MAX_WORDS])
            reordered = similarity < 1.0 and same_words(left, right)
            if len(entry.extracted_text) == 1:
                whole_masked = _whole(theirs_masked) if theirs_masked is not None else None
                _add_reading(entry.extracted_text[0], name, _whole(theirs), whole_masked)
        readings.append(
            _reading(name, other, similarity, reordered, _file_seconds(their_seconds, other))
        )
        found.extend(_found(other, theirs_raw))
    _cover_found_elsewhere(entry, found)
    return readings


def _found(entry: DocumentReport, raw: dict[int, str]) -> list[tuple[int, str, SensitiveMatch]]:
    """Each value a loader's reading of a document was found to hold, by page."""
    matches = entry.sensitive.matches if entry.sensitive else []
    return [
        (number, value, match)
        for number, text in raw.items()
        for value, match in found_values(text, [m for m in matches if m.page == number])
    ]


def _cover_found_elsewhere(
    entry: DocumentReport, found: list[tuple[int, str, SensitiveMatch]]
) -> None:
    """Mask, in every loader's reading of a page, what any loader's reading of it was found to hold.

    Each reading was masked for what was found in it. A name one loader's wording let
    the model recognise, and another's did not, would otherwise stand in the clear in
    the second reading, beside the first where it is covered.
    """
    reveal = entry.sensitive.reveal_used if entry.sensitive else False
    for index, page in enumerate(entry.extracted_text):
        everything = [(value, match) for number, value, match in found if number == page.number]
        here = [(v, m) for v, m in everything if not (reveal and m.revealed is not None)]

        masked = page.masked_readings
        entry.extracted_text[index] = dataclasses.replace(
            page,
            text=_covered(page.text, here),
            readings={name: _covered(text, here) for name, text in page.readings.items()},
            # The masked copies a revealing run keeps are covered for every value found.
            masked_text=(
                None if page.masked_text is None else _covered(page.masked_text, everything)
            ),
            masked_readings=(
                None
                if masked is None
                else {name: _covered(text, everything) for name, text in masked.items()}
            ),
        )


def _covered(text: str, values: list[tuple[str, SensitiveMatch]]) -> str:
    """`text` with each of `values` found in it masked."""
    return mask_matches(text, carried_matches(text, values))[0] if values else text


def _file_seconds(seconds: dict[str, float] | None, entry: DocumentReport) -> float:
    return seconds.get(str(entry.path), 0.0) if seconds else 0.0


def _paged_similarity(left: dict[int, str], right: dict[int, str]) -> tuple[float, bool]:
    """The worst page's similarity, and whether every page that differed was reordered.

    A page only one loader returned counts as a page the other read nothing off.
    """
    worst = 1.0
    differed = False
    reordered = True
    for number in sorted(set(left) | set(right)):
        a, b = words(left.get(number, "")), words(right.get(number, ""))
        similarity = reading_similarity(a[:MAX_WORDS], b[:MAX_WORDS])
        if similarity < 1.0:
            differed = True
            reordered = reordered and same_words(a, b)
        worst = min(worst, similarity)
    return round(worst, 4), differed and reordered


def _reading(
    name: str, entry: DocumentReport, similarity: float, reordered: bool, seconds: float = 0.0
) -> ExtractorReading:
    return ExtractorReading(
        extractor=name,
        characters=sum(page.characters for page in entry.extracted_text),
        mean_coverage_pct=None,
        seconds=seconds,
        granularity="none",
        reads_tables=False,
        similarity=similarity,
        reordered=reordered,
    )
