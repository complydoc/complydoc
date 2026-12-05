"""What `study.py` and `train.py` share: the readers, ParseBench 2's scoring, the measured pages."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from complydoc.extraction.page_model import READERS, page_vector

TEXT_LAYER = "liteparse_markdown"
PIPELINES = {
    "text": TEXT_LAYER,
    "gpt-6-luna": "openai_gpt_6_luna_reasoning_low_parse_with_layout",
    "muse-ember": "muse_ember_1_0_reasoning_low_parse_with_layout_file",
    "reducto-r1-mini": "reducto_r1_mini",
    "datalab-balanced": "datalab_balanced",
    "gemini-3-flash": "google_gemini_3_flash_thinking_minimal_parse_with_layout_file",
    "llamaparse-cost-effective": "llamaparse_cost_effective",
    "llamaparse-agentic": "llamaparse_agentic",
    "llamaparse-agentic-plus": "llamaparse_agentic_plus",
}
"""complydoc's name for each reader, and its pipeline in ParseBench 2's published results."""
assert set(PIPELINES) == set(READERS)

# ParseBench 2's overall score is the mean of six dimensions, each a weighted mean of one metric
# averaged over one subset (parse_bench/evaluation/next_score.py).
DIMENSIONS = {
    "text": [("text", "text_next", 1.0)],
    "formatting": [("text", "formatting_v2", 3 / 4), ("headings", "formatting_v2", 1 / 8),
                   ("strikeout", "formatting_v2", 1 / 16), ("underline", "formatting_v2", 1 / 16)],
    "tables": [("tables", "table_next", 1 / 2), ("complex_table_headers", "table_next", 1 / 8),
               ("financial_tables", "table_next", 1 / 8),
               ("insurance_filing_tables", "table_next", 1 / 8),
               ("dense_tables", "table_next", 1 / 8)],
    "charts": [("charts", "chart_next", 1.0)],
    "layout": [("layout", "layout_grounding_pass_rate", 1.0)],
    "forms": [("forms", "forms_v2", 7 / 8), ("fillable_forms", "forms_v2", 1 / 8)],
}  # fmt: skip
SLOTS: dict[str, list[tuple[str, float]]] = defaultdict(list)
for _slots in DIMENSIONS.values():
    for _subset, _metric, _weight in _slots:
        SLOTS[_subset].append((_metric, _weight))


def page_key(path: str) -> tuple[str, str]:
    parts = Path(path).parts
    return parts[-2], Path(parts[-1]).stem


def read_scores(output: Path, pipeline: str) -> dict[tuple[str, str], dict[str, float | None]]:
    scores: dict[tuple[str, str], dict[str, float | None]] = {}
    for subset, slots in SLOTS.items():
        path = output / subset / pipeline / "_evaluation_results.csv"
        if not path.exists():
            continue
        with path.open() as fh:
            for row in csv.DictReader(fh):
                if "#q" in row["test_id"]:  # a chart's questions, scored with the chart
                    continue
                key = (subset, row["example_id"].partition("/")[2])
                scores[key] = {m: float(row[m]) if row.get(m) else None for m, _ in slots}
    return scores


@dataclass
class Pages:
    keys: list[tuple[str, str]]
    rows: dict[tuple[str, str], dict]
    x: np.ndarray
    """`page_vector` of every page."""
    groups: np.ndarray
    """A hash of each file, so copies of one page land in the same fold."""
    utility: dict[str, np.ndarray]
    """Per reader, each page's share of the overall score: a routed run scores as their sum."""
    gateway: dict[tuple[str, str], str]


def load(parsebench: Path, work: Path) -> Pages:
    output = parsebench / "output" / "parsebench-2"
    data = parsebench / "data_parsebench-2"
    rows = {}
    for line in (work / "pb2.pages.jsonl").read_text().splitlines():
        row = json.loads(line)
        if "error" not in row:
            rows[page_key(row["pdf"])] = row
    gateway = {}
    for line in (work / "pb2.gateway.jsonl").read_text().splitlines():
        row = json.loads(line)
        gateway[page_key(row["pdf"])] = row.get("tier", "agentic_plus")
    thumbs = np.load(work / "pb2.thumbs.npz")
    images = dict(zip((page_key(str(n)) for n in thumbs["names"]), thumbs["images"], strict=True))
    keys = sorted(rows)
    x = np.stack([page_vector(rows[k]["measured"], rows[k]["route"], images[k]) for k in keys])
    groups = np.array([hashlib.sha256(Path(rows[k]["pdf"]).read_bytes()).hexdigest() for k in keys])

    # A page with no rules of a kind leaves that metric undefined, and the official score leaves
    # it out of that average; a page a reader returned nothing for counts as 0.
    reference = read_scores(output, PIPELINES["datalab-balanced"])
    files = {s: len(list((data / s).glob("*.pdf"))) for s in SLOTS}
    denominator = {
        (s, m): files[s]
        - sum(1 for (ss, _), v in reference.items() if ss == s and v.get(m) is None)
        for s, slots in SLOTS.items()
        for m, _ in slots
    }
    utility = {}
    for reader, pipeline in PIPELINES.items():
        scores = read_scores(output, pipeline)
        utility[reader] = np.array(
            [
                sum(
                    (scores.get(k, {}).get(m) or 0.0) * w / denominator[(k[0], m)] / 6 * 100
                    for m, w in SLOTS[k[0]]
                )
                for k in keys
            ]
        )
    return Pages(keys=keys, rows=rows, x=x, groups=groups, utility=utility, gateway=gateway)


def regressor(seed: int = 0):
    import lightgbm as lgb

    return lgb.LGBMRegressor(
        n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=20,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=seed, verbose=-1,
    )  # fmt: skip
