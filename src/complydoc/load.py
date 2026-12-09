"""`cd.load`: one call that gives a document's text safe to hand to a model.

    import complydoc as cd

    doc = cd.load("contracts/acme.pdf")
    doc.text          # identifiers masked, hidden instructions taken out
    doc.verdict       # "ready", "careful", "stop" or "unread"
    doc.langchain()   # or doc.llamaindex(): one Document per page

What `load` does is what `cd.Gateway` does, so a document read here and one an assistant
opens through `complydoc mcp` come out the same. It reads each page with the cheapest
reader that keeps its content (the text layer, or local OCR for a scan), masks identifiers
with the best detection models installed, and takes out passages hidden from a reader or
written as instructions to a model. Nothing leaves the machine.

`load` does not replace a loader you already use. Hand it what that loader returned and
you get the same kind of object back, cleaned:

    docs = cd.load(PyPDFLoader("acme.pdf").load())            # LangChain documents
    nodes = cd.load(SimpleDirectoryReader("contracts").load_data())  # LlamaIndex documents
    clean = cd.load(DocumentConverter().convert("acme.pdf"))  # Docling: a `GatewayResult`

A string is text to clean unless it names a file that exists.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any, overload

from complydoc.gateway import Gateway, GatewayResult
from complydoc.ingest.base import DocumentFormat
from complydoc.loaders.formats import format_of

__all__ = ["load"]

_FILE_NAME_LENGTH = 1024


@overload
def load(
    source: str | os.PathLike[str] | Any, *, gateway: Gateway | None = ...
) -> GatewayResult: ...
@overload
def load(source: Iterable[Any], *, gateway: Gateway | None = ...) -> list[Any]: ...
def load(source: Any, *, gateway: Gateway | None = None, **options: Any) -> Any:
    """`source` read and cleaned: identifiers masked, hidden instructions taken out.

    `source` is one of:

    - a path to a file: gives a `GatewayResult`, with the text in `text` and page by page
      in `pages`.
    - a string: the text cleaned, as a `GatewayResult`. A string that looks like a file
      name but is not a file raises `FileNotFoundError`, so a typo is not read as text.
    - a Docling result or document: its Markdown cleaned, as a `GatewayResult`.
    - a list of LangChain, LlamaIndex or Haystack documents, or of strings: the same list,
      each one cleaned, keeping its type and metadata.

    `gateway` is the `cd.Gateway` to read with; without one, `options` (`block`, `numbered`,
    `engine`, `config`, `tier`, `vision`...) make one. `tier="balanced"` with `vision=`, a
    function of your own that reads a `VisionPage`, sends the pages that tier picks to it.
    `block=True` raises `GatewayBlockedError` for a document that held an instruction to a model
    or could not be read.

    Hidden-instruction detection is the one in `cd.register_instruction_classifier`: a
    classifier registered there is used here, next to the patterns.
    """
    if gateway is not None and options:
        raise TypeError("pass either a gateway or options for one, not both")
    gateway = gateway or Gateway(**options)

    if isinstance(source, os.PathLike):
        return gateway.read(_file(Path(source)))
    if isinstance(source, str):
        if _names_a_file(source):
            return gateway.read(_file(Path(source)))
        return gateway.filter(source)
    markdown = _docling_markdown(source)
    if markdown is not None:
        return gateway.filter(markdown)
    if isinstance(source, Iterable):
        return _documents(list(source), gateway)
    return _documents([source], gateway)[0]


def _file(path: Path) -> Path:
    path = path.expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"no such file: {path}")
    return path


def _names_a_file(text: str) -> bool:
    """Whether a string is meant as a path: it is a file, or reads like a file name."""
    if len(text) > _FILE_NAME_LENGTH or "\n" in text:
        return False
    try:
        if Path(text).expanduser().is_file():
            return True
    except OSError:
        return False
    if any(c.isspace() for c in text.strip()) and "/" not in text:
        return False
    return format_of(text) is not DocumentFormat.OTHER


def _docling_markdown(source: Any) -> str | None:
    """The Markdown of a Docling document, or of a conversion result holding one."""
    document = getattr(source, "document", source)
    export = getattr(document, "export_to_markdown", None)
    if callable(export) and not isinstance(source, str):
        text = export()
        if isinstance(text, str):
            return text
    return None


def _documents(items: list[Any], gateway: Gateway) -> list[Any]:
    from complydoc.loaders.inspection import document_content
    from complydoc.pipeline.steps import _rebuild

    cleaned = []
    for item in items:
        text, metadata = document_content(item)
        result = gateway.filter(text)
        cleaned.append(item if result.text == text else _rebuild(item, result.text, metadata))
    return cleaned
