"""Presets for document parsers, for use with `compare_loaders(..., paths=...)`.

    import complydoc as cd

    report = cd.compare_loaders(
        {
            "pymupdf4llm": PyMuPDF4LLMLoader,
            "docling": cd.parsers.docling(),
            "llamaparse": cd.parsers.llamaparse(tier="cost_effective"),
        },
        paths="./contracts",
        allow_network=True,
    )

Each preset returns a `LoaderSpec`: a factory that builds a loader for one file,
whether the parser sends documents to a hosted service, and the `parsers` entry in
`pricing.yaml` used to estimate its cost per page. The parser libraries are not
dependencies; each preset imports its library when it runs and says what to install
when it is missing.

A hosted preset only runs with `allow_network=True`.
"""

from __future__ import annotations

import importlib
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from complydoc import offline
from complydoc.loaders.formats import extensions
from complydoc.loaders.inspection import SOURCE_KEYS

__all__ = [
    "LoaderSpec",
    "azure_document_intelligence",
    "docling",
    "kreuzberg",
    "llamaparse",
    "markitdown",
    "opendataloader_pdf",
    "pymupdf4llm",
    "readanydoc",
    "unstructured",
]


@dataclass(frozen=True, slots=True)
class LoaderSpec:
    """How to build a loader for one file, and what running it involves."""

    name: str
    factory: Callable[[str], Any]
    """Called with a file path; returns a loader or a list of documents."""
    network: bool = False
    """True when the parser sends documents to a hosted service."""
    price_key: str | None = None
    """Entry under `parsers` in `pricing.yaml`, for the cost per page."""
    tags: tuple[str, ...] = ()
    """Framework and library names shown beside the loader in reports."""
    formats: tuple[str, ...] | None = None
    """File extensions the parser reads, such as `.pdf`, or format names such as `docx`.

    In a comparison over a folder, it is given only these files. None gives it every file.
    """


class _WithSource:
    """Loads through `load`, and adds the file path to documents whose metadata lacks one."""

    def __init__(self, load: Callable[[], Any], path: str) -> None:
        self._load = load
        self._path = path

    def load(self) -> list[Any]:
        documents = list(self._load())
        for document in documents:
            metadata = getattr(document, "metadata", None)
            if isinstance(metadata, dict) and not any(key in metadata for key in SOURCE_KEYS):
                metadata["source"] = self._path
        return documents


def _require(module: str, package: str) -> Any:
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise ImportError(f"this preset needs {package}: pip install {package}") from exc


def _use_downloaded_models() -> None:
    """Tell the Hugging Face hub client to use what is on disk while the network is blocked.

    Docling's models come from the hub, and with them already downloaded the client still asks
    the hub whether they are current. complydoc refuses that connection, so the conversion
    failed on every file with the models sitting in the cache. Offline mode skips the question.
    The client reads the switch as it is imported, so one imported earlier is told directly.
    """
    if not offline.blocking():
        return
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    constants = getattr(sys.modules.get("huggingface_hub"), "constants", None)
    if constants is not None and not getattr(constants, "HF_HUB_OFFLINE", False):
        constants.HF_HUB_OFFLINE = True


def docling(export: Literal["markdown", "chunks"] = "markdown", **options: Any) -> LoaderSpec:
    """Docling through `langchain-docling`, run locally.

    `export="markdown"` returns one document per file; `"chunks"` returns Docling's
    own chunks. `options` are passed to `DoclingLoader`.
    """

    def factory(path: str) -> _WithSource:
        _use_downloaded_models()
        # The `local` extra is what converts on this machine; without it the
        # package can only reach a Docling service.
        loader_module = _require("langchain_docling.loader", '"langchain-docling[local]"')
        export_type = (
            loader_module.ExportType.MARKDOWN
            if export == "markdown"
            else loader_module.ExportType.DOC_CHUNKS
        )
        loader = loader_module.DoclingLoader(file_path=path, export_type=export_type, **options)
        return _WithSource(loader.load, path)

    return LoaderSpec(
        name="docling",
        factory=factory,
        price_key="docling",
        tags=("LangChain", "Docling"),
        formats=extensions(("pdf", "docx", "xlsx", "pptx", "html", "markdown", "image")),
    )


def opendataloader_pdf(**options: Any) -> LoaderSpec:
    """OpenDataLoader PDF through `langchain-opendataloader-pdf`, run locally.

    Java 11+ must be on the PATH. `options` are passed to
    `OpenDataLoaderPDFLoader`; its default uses the local Java engine.
    """

    def factory(path: str) -> _WithSource:
        module = _require("langchain_opendataloader_pdf", "langchain-opendataloader-pdf")
        loader = module.OpenDataLoaderPDFLoader(file_path=path, **options)
        return _WithSource(lambda: _numbered_from_one(loader.load()), path)

    return LoaderSpec(
        name="opendataloader",
        factory=factory,
        tags=("LangChain", "OpenDataLoader PDF"),
        formats=extensions(("pdf",)),
    )


def _numbered_from_one(documents: list[Any]) -> list[Any]:
    """Pages numbered from 1 in `page`, under the key complydoc reads as counting from 1.

    It numbers a PDF's pages from 1 in `page`, where LangChain's loaders count from 0, and it
    leaves empty pages out. Told apart from the file alone, a PDF whose last page is empty looked
    counted from 0, and every page was placed one late. The preset knows how this loader counts.
    """
    for document in documents:
        metadata = (
            document.get("metadata")
            if isinstance(document, dict)
            else getattr(document, "metadata", None)
        )
        if (
            isinstance(metadata, dict)
            and isinstance(metadata.get("page"), int)
            and "page_number" not in metadata
        ):
            metadata["page_number"] = metadata.pop("page")
    return documents


def markitdown(**options: Any) -> LoaderSpec:
    """Microsoft MarkItDown through the `markitdown` package, run locally.

    Returns one Markdown document per file. MarkItDown does not split pages, so the
    document carries no page metadata. `options` are passed to `MarkItDown`.
    """

    def factory(path: str) -> _WithSource:
        module = _require("markitdown", "markitdown")
        converter = module.MarkItDown(**options)

        def load() -> list[dict[str, Any]]:
            result = converter.convert(path)
            return [{"page_content": result.text_content, "metadata": {"source": path}}]

        return _WithSource(load, path)

    return LoaderSpec(
        name="markitdown",
        factory=factory,
        tags=("MarkItDown",),
        formats=extensions(("pdf", "docx", "pptx", "xlsx", "html")),
    )


def pymupdf4llm(*, page_chunks: bool = True, **options: Any) -> LoaderSpec:
    """PyMuPDF4LLM through the `pymupdf4llm` package, run locally on PDFs.

    Returns one Markdown document per page, numbered from 1 as `page_number`, or one
    document per file with `page_chunks=False`. `options` are passed to `to_markdown`.
    """

    def factory(path: str) -> _WithSource:
        module = _require("pymupdf4llm", "pymupdf4llm")

        def load() -> list[dict[str, Any]]:
            result = module.to_markdown(path, page_chunks=page_chunks, **options)
            if not page_chunks:
                return [{"page_content": result, "metadata": {"source": path}}]
            return _numbered_from_one(
                [
                    {"page_content": page["text"], "metadata": {**page["metadata"], "source": path}}
                    for page in result
                ]
            )

        return _WithSource(load, path)

    return LoaderSpec(
        name="pymupdf4llm",
        factory=factory,
        tags=("PyMuPDF4LLM",),
        formats=extensions(("pdf",)),
    )


def kreuzberg(**options: Any) -> LoaderSpec:
    """Kreuzberg through its Python package, run locally.

    Returns one document per file. `options` are passed to `ExtractionConfig`.
    """

    def factory(path: str) -> _WithSource:
        module = _require("kreuzberg", "kreuzberg")
        config = module.ExtractionConfig(**options)

        def load() -> list[dict[str, Any]]:
            result = module.extract_file_sync(path, config=config)
            return [{"page_content": result.content, "metadata": {"source": path}}]

        return _WithSource(load, path)

    return LoaderSpec(
        name="kreuzberg",
        factory=factory,
        tags=("Kreuzberg",),
        formats=extensions(("pdf", "docx", "xlsx", "pptx", "html", "image")),
    )


def readanydoc(
    *, split: Literal["page", "block", "document"] = "page", **options: Any
) -> LoaderSpec:
    """ReadAnyDoc through `langchain-readanydoc`.

    ReadAnyDoc runs on this machine, but a vision model reads each page: Claude on your own
    `ANTHROPIC_API_KEY` by default, so pages leave the machine and it needs
    `allow_network=True`. `split="page"` returns one Markdown document per page, numbered
    from 1 as `page_number`, `"block"` one per block and `"document"` one per file.
    `options` are passed to `readanydoc.parse`.

    ReadAnyDoc 0.4.13 requires Python 3.12 or 3.13. The provider can receive
    unmasked pages. Check the first document's `warnings` metadata for fallbacks.
    """

    def factory(path: str) -> _WithSource:
        module = _require("langchain_readanydoc", "langchain-readanydoc")
        loader = module.ReadAnyDocLoader(path, split=split, **options)
        return _WithSource(lambda: _numbered_from_one(loader.load()), path)

    return LoaderSpec(
        name="readanydoc",
        factory=factory,
        tags=("LangChain", "ReadAnyDoc"),
        network=True,
        formats=extensions(("pdf", "docx", "xlsx", "pptx", "image")),
    )


def unstructured(
    *,
    api: bool = False,
    api_key: str | None = None,
    strategy: Literal["fast", "hi_res", "ocr_only", "auto"] = "fast",
    **options: Any,
) -> LoaderSpec:
    """Unstructured through `langchain-unstructured`.

    `api=True` partitions through the hosted Unstructured API. `options` are passed
    to `UnstructuredLoader`.
    """

    def factory(path: str) -> _WithSource:
        module = _require("langchain_unstructured", "langchain-unstructured")
        arguments: dict[str, Any] = {"partition_via_api": api, "strategy": strategy, **options}
        if api_key is not None:
            arguments["api_key"] = api_key
        loader = module.UnstructuredLoader(file_path=path, **arguments)
        return _WithSource(loader.load, path)

    return LoaderSpec(
        name="unstructured-api" if api else "unstructured",
        factory=factory,
        tags=("LangChain", "Unstructured"),
        network=api,
        price_key="unstructured_api" if api else None,
    )


_LLAMAPARSE_TIERS = ("fast", "cost_effective", "agentic", "agentic_plus")


def llamaparse(
    *,
    api_key: str | None = None,
    tier: Literal["fast", "cost_effective", "agentic", "agentic_plus"] = "cost_effective",
    **options: Any,
) -> LoaderSpec:
    """LlamaParse, hosted, through the `llama-parse` package.

    `tier` selects the price entry; parsing options such as the mode are passed in
    `options` to `LlamaParse`.
    """
    if tier not in _LLAMAPARSE_TIERS:
        raise ValueError(f"tier must be one of {', '.join(_LLAMAPARSE_TIERS)}")

    def factory(path: str) -> _WithSource:
        module = _require("llama_parse", "llama-parse")
        arguments: dict[str, Any] = {"result_type": "markdown", **options}
        if api_key is not None:
            arguments["api_key"] = api_key
        parser = module.LlamaParse(**arguments)
        return _WithSource(lambda: parser.load_data(path), path)

    return LoaderSpec(
        name=f"llamaparse-{tier.replace('_', '-')}",
        factory=factory,
        tags=("LlamaParse",),
        network=True,
        price_key=f"llamaparse_{tier}",
    )


_AZURE_PRICES = {"prebuilt-read": "azure_read", "prebuilt-layout": "azure_layout"}


def azure_document_intelligence(
    *,
    endpoint: str,
    api_key: str,
    model: str = "prebuilt-layout",
    mode: Literal["markdown", "page", "single"] = "markdown",
    **options: Any,
) -> LoaderSpec:
    """Azure AI Document Intelligence, hosted, through Azure's own SDK.

    `mode="markdown"` returns one Markdown document per file, `"single"` one plain
    text document, and `"page"` one document per page, numbered from 1 as
    `page_number`. `options` are passed to `begin_analyze_document`, such as
    `features`.

    This went through `langchain-community`'s loader until LangChain archived that
    package in June 2026. It calls the SDK that loader wrapped, with the same
    request, so the text is the same.
    """
    if mode not in ("markdown", "page", "single"):
        raise ValueError("mode must be one of markdown, page, single")

    def factory(path: str) -> _WithSource:
        sdk = _require("azure.ai.documentintelligence", "azure-ai-documentintelligence")
        credentials = _require("azure.core.credentials", "azure-ai-documentintelligence")
        client = sdk.DocumentIntelligenceClient(
            endpoint=endpoint, credential=credentials.AzureKeyCredential(api_key)
        )

        def load() -> list[dict[str, Any]]:
            with open(path, "rb") as file:
                poller = client.begin_analyze_document(
                    model,
                    body=file,
                    content_type="application/octet-stream",
                    output_content_format="markdown" if mode == "markdown" else "text",
                    **options,
                )
                result = poller.result()
            if mode == "page":
                return [
                    {
                        "page_content": " ".join(line.content for line in page.lines or []),
                        "metadata": {"source": path, "page_number": page.page_number},
                    }
                    for page in result.pages or []
                ]
            return [{"page_content": result.content or "", "metadata": {"source": path}}]

        return _WithSource(load, path)

    return LoaderSpec(
        name=f"azure-{model}",
        factory=factory,
        tags=("Azure Document Intelligence",),
        network=True,
        price_key=_AZURE_PRICES.get(model),
        # prebuilt-read and prebuilt-layout; Office and HTML files are read as text only.
        formats=extensions(("pdf", "image", "docx", "xlsx", "pptx", "html")),
    )
