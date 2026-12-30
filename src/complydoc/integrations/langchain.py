"""complydoc steps as LangChain document transformers.

from complydoc.integrations.langchain import ComplydocTransformer

transformer = ComplydocTransformer(cd.MaskIdentifiers())
documents = transformer.transform_documents(documents)
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from complydoc.gateway import GatewayResult
from complydoc.pipeline.steps import Step

try:
    from langchain_core.documents import BaseDocumentTransformer, Document
except ImportError as exc:
    raise ImportError(
        "complydoc.integrations.langchain needs langchain-core: pip install langchain-core"
    ) from exc

__all__ = ["ComplydocTransformer", "as_transformer", "to_documents"]


class ComplydocTransformer(BaseDocumentTransformer):  # type: ignore[misc]
    """A `BaseDocumentTransformer` that runs one complydoc step on the documents it is given."""

    def __init__(self, step: Step) -> None:
        self.step = step

    def transform_documents(self, documents: Sequence[Any], **kwargs: Any) -> list[Any]:
        return self.step.transform_documents(documents, **kwargs)

    async def atransform_documents(self, documents: Sequence[Any], **kwargs: Any) -> list[Any]:
        return await self.step.atransform_documents(documents, **kwargs)


def as_transformer(step: Step) -> ComplydocTransformer:
    """`step` as a LangChain document transformer: the same as `ComplydocTransformer(step)`."""
    return ComplydocTransformer(step)


def to_documents(result: GatewayResult) -> list[Any]:
    """The pages of a gateway result as LangChain documents."""
    return [
        Document(page_content=text, metadata=result.metadata(page))
        for page, text in (result.pages or ((None, result.text),))
    ]
