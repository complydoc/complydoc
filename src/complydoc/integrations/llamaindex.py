"""complydoc steps as LlamaIndex transform components.

from complydoc.integrations.llamaindex import as_transform

pipeline = IngestionPipeline(transformations=[splitter, as_transform(cd.MaskIdentifiers())])
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from complydoc.gateway import GatewayResult
from complydoc.pipeline.steps import Step

__all__ = ["as_transform", "to_documents"]


def as_transform(step: Step) -> Any:
    """`step` as a `llama_index.core` `TransformComponent`."""
    try:
        from llama_index.core.schema import TransformComponent
    except ImportError as exc:
        raise ImportError(
            "as_transform needs llama-index-core: pip install llama-index-core"
        ) from exc

    class ComplydocTransform(TransformComponent):  # type: ignore[misc]
        def __call__(self, nodes: Sequence[Any], **kwargs: Any) -> list[Any]:
            return step(nodes, **kwargs)

    return ComplydocTransform()


def to_documents(result: GatewayResult) -> list[Any]:
    """The pages of a gateway result as LlamaIndex documents."""
    try:
        from llama_index.core import Document
    except ImportError as exc:
        raise ImportError(
            "to_documents needs llama-index-core: pip install llama-index-core"
        ) from exc

    return [
        Document(text=text, metadata=result.metadata(page))
        for page, text in (result.pages or ((None, result.text),))
    ]
