"""Trace dataclasses for `cd.observe` ingestion pipeline reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "StageDocument",
    "StageIdentifier",
    "StagePreview",
    "StageWarning",
    "Trace",
    "TraceStage",
]


@dataclass(frozen=True, slots=True)
class StageIdentifier:
    """An identifier in what a stage passed on, or, for an embedding stage, sent."""

    fingerprint: str
    label: str
    masked: str
    severity: str
    occurrences: int
    evidence: str = "pattern"
    """As a match's: `model` where the name model found it, which a stage scanned by
    patterns alone could not have, so it is not missing from such a stage."""
    items: list[int] = field(default_factory=list)
    """For a vector store's step, which of the items it stored hold this identifier, as
    positions in the step's `ids`: what to delete to take it out of the index."""


@dataclass(frozen=True, slots=True)
class StagePreview:
    """One item a stage passed on, or for an embedding stage sent, as the viewer shows it."""

    source: str | None
    page: int | None
    characters: int
    tokens: int | None
    text: str
    """The start of the item's text, identifiers masked unless the run revealed them."""
    metadata: dict[str, str] = field(default_factory=dict)
    """Its metadata values as text, masked likewise and cut short."""


@dataclass(frozen=True, slots=True)
class StageDocument:
    """Schema 18: what a stage passed on, or for an embedding or store stage was given, of
    one document, so a document can be followed from its loader to where it was sent."""

    source: str
    items: int
    """Pages, documents, chunks or texts, as the stage handled them."""
    characters: int
    empty: int
    """Items with no text."""
    identifiers: list[str] = field(default_factory=list)
    """Fingerprints of the identifiers in them, as the stage's `identifiers` lists them."""


@dataclass(frozen=True, slots=True)
class StageWarning:
    """Schema 18: something wrong with what a stage passed on that raised no error: a
    document that loaded no text, garbled text, near-empty chunks, a text too long for
    the embedding model."""

    code: str
    message: str
    sources: list[str] = field(default_factory=list)
    """The documents it concerns, where it concerns some and not the whole stage."""


@dataclass(frozen=True, slots=True)
class TraceStage:
    """One step of an observed ingestion pipeline: a loader, a splitter, a transformer, an
    embedding call, or a function of the caller's own marked with `@cd.stage`."""

    index: int
    kind: str
    """`load`, `transform`, `split`, `embed`, `store` or `custom`."""
    component: str
    """The class, or the function's name."""
    module: str
    method: str
    seconds: float
    """Time spent inside the stage, not counting what the caller did between items of a
    stage read lazily."""
    tags: list[str] = field(default_factory=list)
    parameters: dict[str, Any] = field(default_factory=dict)
    """The component's settings, such as a splitter's `chunk_size`, read from its
    attributes. Values that look like secrets are left out and long text is cut."""
    documents_in: int | None = None
    documents_out: int | None = None
    """For an embedding stage, the texts it was given are its input, and it has none out."""
    characters_in: int | None = None
    characters_out: int | None = None
    sources: list[str] = field(default_factory=list)
    """The documents named in what the stage passed on, as the report names them."""
    scanned: str = "off"
    """How the output was scanned: `full`, with the name model, `patterns`, or `off`."""
    identifiers: list[StageIdentifier] = field(default_factory=list)
    """Identifiers in the output, or in the texts sent for an embedding stage."""
    hidden: int | None = None
    """Hidden or instruction-like passages of medium severity or above. None unscanned."""
    metadata_keys: list[str] = field(default_factory=list)
    metadata_keys_added: list[str] = field(default_factory=list)
    path_keys: list[str] = field(default_factory=list)
    """Metadata keys whose values are absolute file paths."""
    connections: list[str] = field(default_factory=list)
    """Lookups and connections made while the stage ran."""
    hosts: list[str] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)
    """For a vector store, the ID it stored each item under, in the order it was given
    them. An ID that holds a path or an identifier is kept as an empty string, so the
    report does not carry the value; empty where the store gave none."""
    vectors: int | None = None
    dimensions: int | None = None
    chunks: int | None = None
    """For a split stage, its place in the report's `chunks`."""
    parent: int | None = None
    """The stage this one ran inside: a directory loader's loader for one file, say."""
    started: float = 0.0
    """Seconds from the start of the block to when the stage was called."""
    tokens_in: int | None = None
    tokens_out: int | None = None
    """Tokens in what the stage was given and passed on, counted with the headline model's
    encoding; for an embedding stage, `tokens_in` is what it sent."""
    usd: float | None = None
    """What the stage cost, where it sent text to a priced model: an embedding call."""
    usd_basis: str | None = None
    """`estimated` from the price table, or `unpriced` for a model the table does not list."""
    previews: list[StagePreview] = field(default_factory=list)
    finished: bool = True
    """False for a stage read lazily whose items were not all taken before the block ended."""
    error: str | None = None
    traceback: str | None = None
    """Schema 18: where the error was raised, file paths shortened and identifiers masked."""
    documents: list[StageDocument] = field(default_factory=list)
    """Schema 18: what the stage handled of each document."""
    warnings: list[StageWarning] = field(default_factory=list)
    """Schema 18."""


@dataclass(frozen=True, slots=True)
class Trace:
    """Schema 17, with schema 18's documents, warnings and tracebacks on each stage: an
    ingestion pipeline observed with `cd.observe`, stage by stage."""

    name: str
    scan: str
    """`patterns`, `full` or `off`."""
    seconds: float
    """The block's wall time."""
    overhead_seconds: float
    """What observing cost: reading settings as stages ran, and scanning at the end."""
    stages: list[TraceStage] = field(default_factory=list)
    kind: str = "pipeline"
    """`pipeline`, observed with `cd.observe`. The viewer makes an audit's own trace from
    each document's timing, with the kind `audit`."""
    connections_outside: list[str] = field(default_factory=list)
    """Lookups and connections made in the block but outside any stage."""
    libraries: dict[str, str] = field(default_factory=dict)
    """The libraries whose classes were observed, with their versions."""
    error: str | None = None
    """What the block raised, if it did."""
    unscanned: dict[str, str] = field(default_factory=dict)
    """Schema 19: the kinds of identifier the run could not look for, by label, with why:
    names, where no name model is installed. They are neither counted nor masked."""
