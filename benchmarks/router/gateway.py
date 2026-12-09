"""LlamaIndex's Parse Gateway, the page router it published, run on every page of a benchmark.

    python benchmarks/router/gateway.py ../ParseBench/data_parsebench-2 work/pb2.gateway.jsonl

A port of `classifyPageTier` in run-llama/parse-gateway (src/routes/api/is-complex.ts), with layout
complexity included, over LiteParse's own `is_complex`. A page with nothing to escalate stays with
LiteParse; the rest go to LlamaParse's cost-effective, agentic or agentic-plus tier. Needs
`liteparse` (`uv sync --extra liteparse` in the ParseBench checkout).
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

from liteparse import LiteParse

RANK = {"cost_effective": 0, "agentic": 1, "agentic_plus": 2}
FLOOR = {
    "no-text": "cost_effective",
    "scanned": "agentic",
    "sparse-text": "agentic",
    "embedded-images": "agentic",
    "garbled": "agentic_plus",
    "vector-text": "agentic_plus",
}


def higher(a: str, b: str) -> str:
    return a if RANK[a] >= RANK[b] else b


def tier_for(reason: str, page) -> str:
    if reason == "sparse-text" and page.text_coverage < 0.05 and not page.full_page_image:
        return "agentic_plus"
    if (
        reason == "embedded-images"
        and page.image_block_count >= 3
        and page.image_coverage > page.largest_image_coverage * 1.5
    ):
        return "agentic_plus"
    if (
        reason == "vector-text"
        and page.uncovered_vector_area is not None
        and page.uncovered_vector_area >= 20000
    ):
        return "agentic_plus"
    return FLOOR.get(reason, "agentic")


def classify(page) -> str:
    layout = page.layout
    complex_layout = bool(layout and layout.is_complex)
    if not page.needs_ocr and not complex_layout:
        return "liteparse"
    tier = "cost_effective"
    for reason in page.reasons:
        tier = higher(tier, tier_for(reason, page))
    if len(page.reasons) >= 3 and tier == "agentic":
        tier = "agentic_plus"
    if layout:
        if layout.ruled_table_coverage > 0.3:
            tier = higher(tier, "agentic_plus")
        elif "table-likely" in layout.reasons:
            tier = higher(tier, "agentic")
        if layout.column_count >= 3:
            tier = higher(tier, "agentic_plus")
        elif layout.column_count == 2:
            tier = higher(tier, "agentic")
        if layout.figure_coverage >= 0.35:
            tier = higher(tier, "agentic_plus")
        if len(layout.reasons) >= 2 and tier == "cost_effective":
            tier = "agentic"
    return tier


def measurements(page) -> dict:
    flat = {k: v for k, v in dataclasses.asdict(page).items() if not isinstance(v, dict | list)}
    if page.layout:
        flat |= {
            f"layout_{k}": v
            for k, v in dataclasses.asdict(page.layout).items()
            if not isinstance(v, dict | list)
        }
    return flat


def main() -> None:
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    parser = LiteParse(quiet=True, num_workers=1, output_format="markdown", ocr_enabled=False)
    with out.open("w") as fh:
        for path in sorted(root.rglob("*.pdf")):
            try:
                page = parser.is_complex(str(path))[0]
                row = {"pdf": str(path), "tier": classify(page), "stats": measurements(page)}
            except Exception as exc:
                row = {"pdf": str(path), "error": repr(exc)[:200]}
            fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
