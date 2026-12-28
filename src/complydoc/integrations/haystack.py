"""complydoc steps as Haystack components.

from complydoc.integrations.haystack import as_component

pipeline.add_component("mask", as_component(cd.MaskIdentifiers()))
pipeline.connect("splitter.documents", "mask.documents")

A pipeline holding complydoc's own steps can be saved with `pipeline.dumps()`. Haystack loads
only the modules it is told to trust:

Pipeline.loads(saved, allowed_modules=["complydoc.integrations.haystack"])
"""

# No `from __future__ import annotations`: Haystack reads a component's sockets from the
# types `run` is annotated with, and a string is not a type it can connect.
import contextlib
import functools
from typing import Any

from complydoc.config.schema import Config
from complydoc.pipeline.steps import DropHiddenPassages, MaskIdentifiers, Step, StripPathMetadata

__all__ = ["as_component"]

_SAVED_STEPS: dict[type[Step], tuple[str, ...]] = {
    MaskIdentifiers: ("metadata",),
    DropHiddenPassages: ("drop_document",),
    StripPathMetadata: (),
}
"""The steps a saved pipeline can name, and the options each is made with."""


def as_component(step: Step) -> Any:
    """`step` as a `haystack` component: documents in, documents out."""
    return _component()(step)


@functools.cache
def _component() -> Any:
    """The component class, made once: Haystack registers each class it is given."""
    try:
        from haystack import Document, component, default_to_dict
    except ImportError as exc:
        raise ImportError("as_component needs haystack-ai: pip install haystack-ai") from exc

    @component
    class ComplydocComponent:
        def __init__(self, step: Step) -> None:
            self.step = step

        def to_dict(self) -> dict[str, Any]:
            saved: dict[str, Any] = default_to_dict(self, step=_step_to_dict(self.step))
            return saved

        @classmethod
        def from_dict(cls, data: dict[str, Any]) -> "ComplydocComponent":
            return cls(_step_from_dict(data["init_parameters"]["step"]))

        @component.output_types(documents=list[Document])  # type: ignore[untyped-decorator,unused-ignore]
        def run(self, documents: list[Document]) -> dict[str, list[Document]]:
            return {"documents": self.step.transform_documents(documents)}

        @component.output_types(documents=list[Document])  # type: ignore[untyped-decorator,unused-ignore]
        async def run_async(self, documents: list[Document]) -> dict[str, list[Document]]:
            return {"documents": await self.step.atransform_documents(documents)}

    return ComplydocComponent


def _step_to_dict(step: Step) -> dict[str, Any]:
    options = _SAVED_STEPS.get(type(step))
    if options is None:
        raise TypeError(
            f"{type(step).__name__} cannot be saved with a pipeline: only complydoc's own steps can"
        )
    saved: dict[str, Any] = {"name": step.name}
    saved.update({option: getattr(step, option) for option in options})
    if step.config is not None:
        saved["config"] = step.config.model_dump(mode="json")
    return saved


def _step_from_dict(saved: dict[str, Any]) -> Step:
    options = dict(saved)
    name = options.pop("name")
    made = next((step for step in _SAVED_STEPS if step.name == name), None)
    if made is None:
        raise ValueError(f"no complydoc step is named {name!r}")
    if options.get("config") is not None:
        options["config"] = Config.model_validate(options["config"])
    return made(**options)


# Loading a saved pipeline imports this module and looks the class up among the registered
# components, so it is made here when Haystack is installed.
with contextlib.suppress(ImportError):
    _component()
