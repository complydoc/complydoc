"""Which reader each page should go to, learned from how readers scored on a public benchmark.

    model = ReaderModel.load()
    scores = model.predict(page_vector(page, route, thumbnail(path, 0)))
    # {"text": 41.2, "gpt-6-luna": 77.9, "llamaparse-agentic": 90.3, ...}

The rules in `routing` say when a page has no text worth reading. They cannot say which of
several readers will parse it well: whether a chart's values, a table's cells or the boxes of a
layout come back depends on the reader. This model predicts, for every reader it knows, the score
ParseBench 2 would give that reader on the page, from what complydoc measures on the page and a
small picture of it. It was trained on the outputs ParseBench 2 publishes for each reader and the
official scorer's verdict on them, page by page. `benchmarks/router` holds the training and the
measurements.

A score is on ParseBench 2's overall scale, 0 to 100: what the reader would score if every page
were like this one, with each page weighted as the benchmark weights it. A chart page, which the
benchmark counts heavily and the text layer cannot carry, is worth more points than a page of
prose.

The model is a gradient-boosted tree ensemble per reader, stored as plain arrays and evaluated
here with numpy, so it adds no dependency.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from complydoc.ingest.base import Page

__all__ = [
    "READERS",
    "THUMBNAIL",
    "ReaderModel",
    "TextOrVision",
    "measured_vector",
    "page_measurements",
    "page_vector",
    "thumbnail",
]

THUMBNAIL = 224
"""Side of the square, in pixels, a page is drawn into for the model."""

READERS: dict[str, float] = {
    "text": 0.0,
    "gpt-6-luna": 0.127,
    "muse-ember": 0.16,
    "reducto-r1-mini": 0.1,
    "datalab-balanced": 0.4,
    "gemini-3-flash": 0.885,
    "llamaparse-cost-effective": 0.375,
    "llamaparse-agentic": 1.25,
    "llamaparse-agentic-plus": 2.813,
}
"""The readers the model knows, with the US cents per page the ParseBench 2 leaderboard lists.

`text` is the page's own text layer. The others are the leaderboard's GPT-6 luna (low reasoning),
Muse Ember 1.0 (low), Reducto r-1-mini, Datalab Balanced, Gemini 3 Flash (minimal thinking) and
LlamaParse's Cost Effective, Agentic and Agentic Plus tiers.
"""

_MEASURED = (
    "characters", "control", "sensible", "image_share", "text_share", "invisible", "images",
    "text_blocks", "tables", "ruled", "merged", "header_depth", "rows_compared", "rows_intact",
    "fonts", "width", "height", "rotation", "dpi",
)  # fmt: skip


def page_measurements(page: Page) -> dict[str, float | None]:
    """What the routing rules measure on `page`, as numbers."""
    from complydoc.extraction import routing

    ruled = [table for table in page.tables if table.detected_by == "lines"]
    return {
        "characters": len(page.text),
        "control": routing._control_share(page.text),
        "sensible": routing._sensible_share(page.text),
        "image_share": routing._image_share(page),
        "text_share": routing._text_share(page),
        "invisible": page.invisible_text_share,
        "images": len(page.image_blocks),
        "text_blocks": len(page.text_blocks),
        "tables": len(page.tables),
        "ruled": len(ruled),
        "merged": sum(table.merged_cells for table in ruled),
        "header_depth": max((table.header_depth for table in ruled), default=0),
        "rows_compared": sum(table.rows_compared or 0 for table in ruled),
        "rows_intact": sum(table.rows_intact or 0 for table in ruled),
        "fonts": len(page.fonts),
        "width": page.width_pt,
        "height": page.height_pt,
        "rotation": page.rotation,
        "dpi": page.estimated_dpi(),
        "embedded": float(page.embedded_fonts is True),
        "native": float(page.text_source == "native"),
    }


def thumbnail(
    path: Path, index: int, size: int = THUMBNAIL, *, pdf: Any | None = None
) -> np.ndarray:
    """Page `index` of the PDF at `path` in grey, fitted into a white `size` square."""
    from PIL import Image

    if pdf is None:
        import pypdfium2 as pdfium

        doc: Any = pdfium.PdfDocument(str(path))
        owns_pdf = True
    else:
        doc = pdf
        owns_pdf = False
    try:
        page = doc[index]
        width, height = page.get_size()
        image = page.render(scale=2 * size / max(width, height, 1)).to_pil().convert("L")
    finally:
        if owns_pdf:
            doc.close()
    image.thumbnail((size, size))
    canvas = Image.new("L", (size, size), 255)
    canvas.paste(image, ((size - image.width) // 2, (size - image.height) // 2))
    return np.asarray(canvas, dtype=np.uint8)


def measured_vector(measured: dict[str, float | None], route: str) -> np.ndarray:
    """The measurements and the rules' route as numbers, without the picture."""
    values = [-1.0 if measured.get(k) is None else float(measured[k] or 0) for k in _MEASURED]
    values += [float(measured["embedded"] or 0), float(measured["native"] or 0)]
    values.append(float(route == "vision"))
    return np.asarray(values, dtype=np.float32)


def page_vector(measured: dict[str, float | None], route: str, image: np.ndarray) -> np.ndarray:
    """The reader model's input: `measured_vector`, and what the picture shows.

    From the picture: how much ink and where, how busy its edges are, its tones, and the page
    shrunk to 24 by 24 pixels.
    """
    from PIL import Image

    values = list(measured_vector(measured, route))
    pixels = image.astype(np.float32) / 255.0
    ink = 1 - pixels
    values += [
        float(ink.mean()), float(ink.std()), float((ink > 0.5).mean()),
        float(np.abs(np.diff(pixels, axis=1)).mean()),
        float(np.abs(np.diff(pixels, axis=0)).mean()),
        float((ink.mean(1) > 0.02).mean()), float((ink.mean(0) > 0.02).mean()),
    ]  # fmt: skip
    values += list(np.histogram(pixels, bins=8, range=(0, 1))[0] / pixels.size)
    small = Image.fromarray(image).resize((24, 24), Image.Resampling.BILINEAR)
    values += list(np.asarray(small, np.float32).ravel() / 255.0)
    return np.asarray(values, dtype=np.float32)


@dataclass(frozen=True, slots=True)
class _Trees:
    """One reader's ensemble. A node's child below 0 is leaf `~child`."""

    feature: np.ndarray
    threshold: np.ndarray
    left: np.ndarray
    right: np.ndarray
    leaf: np.ndarray
    roots: np.ndarray
    leaf_offsets: np.ndarray

    def predict(self, x: np.ndarray) -> float:
        total = 0.0
        for tree, node in enumerate(self.roots):
            while node >= 0:
                node = (
                    self.left[node]
                    if x[self.feature[node]] <= self.threshold[node]
                    else self.right[node]
                )
            total += float(self.leaf[self.leaf_offsets[tree] + ~node])
        return total


def _raw() -> dict[str, Any]:
    raw: dict[str, Any] = json.loads(
        (files("complydoc.extraction") / "reader_router.json").read_text()
    )
    return raw


def _trees(arrays: dict[str, list[float]]) -> _Trees:
    return _Trees(**{key: np.asarray(value) for key, value in arrays.items()})


@dataclass(frozen=True, slots=True)
class ReaderModel:
    readers: dict[str, _Trees]
    size: int
    """Length of the input vector."""
    trained_on: str

    @classmethod
    @cache
    def load(cls) -> ReaderModel:
        raw = _raw()
        readers = {name: _trees(arrays) for name, arrays in raw["readers"].items()}
        return cls(readers=readers, size=raw["features"], trained_on=raw["trained_on"])

    def predict(self, vector: np.ndarray) -> dict[str, float]:
        if vector.shape != (self.size,):
            raise ValueError(f"expected {self.size} features, got {vector.shape}")
        return {name: trees.predict(vector) for name, trees in self.readers.items()}


@dataclass(frozen=True, slots=True)
class TextOrVision:
    """Whether a page's text layer will do, or a vision reader would read it better.

    Two ensembles over `measured_vector`. `quality` predicts the share of the page's words the
    text layer carries (word F1 against a transcription), learned from about 69,000 public pages
    whose text is known: DocLayNet and olmOCR-mix. `gain` predicts the points a vision reader
    adds on the page, learned from ParseBench 2. Each prediction is turned into its rank among
    the public pages, so neither scale dominates, and the two ranks are added.
    """

    quality: _Trees
    gain: _Trees
    quality_quantiles: np.ndarray
    gain_quantiles: np.ndarray
    score_quantiles: np.ndarray
    """The combined score on the public pages, at each percent."""

    @classmethod
    @cache
    def load(cls) -> TextOrVision:
        raw = _raw()["text_or_vision"]
        return cls(
            quality=_trees(raw["quality"]),
            gain=_trees(raw["gain"]),
            quality_quantiles=np.asarray(raw["quality_quantiles"]),
            gain_quantiles=np.asarray(raw["gain_quantiles"]),
            score_quantiles=np.asarray(raw["score_quantiles"]),
        )

    def predict(self, vector: np.ndarray) -> tuple[float, float, float]:
        """The words the text layer keeps (0 to 1), the points vision adds, and their score."""
        quality, gain = self.quality.predict(vector), self.gain.predict(vector)
        return quality, gain, self.score(quality, gain)

    def score(self, quality: float, gain: float) -> float:
        percent = np.linspace(0, 1, len(self.quality_quantiles))
        return float(
            np.interp(gain, self.gain_quantiles, percent)
            + 1
            - np.interp(quality, self.quality_quantiles, percent)
        )

    def threshold(self, vision_pct: float) -> float:
        """The score above which `vision_pct` percent of the public pages would go to vision."""
        return float(
            np.interp(
                1 - vision_pct / 100,
                np.linspace(0, 1, len(self.score_quantiles)),
                self.score_quantiles,
            )
        )
