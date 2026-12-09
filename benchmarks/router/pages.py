"""What complydoc sees on each page of a benchmark: its route, its measurements, a thumbnail.

    python benchmarks/router/pages.py ../ParseBench/data_parsebench-2 work/pb2

Writes `<out>.pages.jsonl` and `<out>.thumbs.npz`. Runs in complydoc's own environment. Each
benchmark file is one page; a file with more pages is described by its first.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np


def describe(path: str) -> dict:
    from complydoc.config.schema import RoutingConfig
    from complydoc.extraction.page_model import page_measurements
    from complydoc.extraction.routing import plan_routes
    from complydoc.ingest.base import IngestOptions
    from complydoc.ingest.pdf import PdfLoader

    try:
        document = PdfLoader().load(Path(path), IngestOptions())
        plan = plan_routes(document, RoutingConfig())
    except Exception as exc:  # a file the loader cannot open is reported, not fatal
        return {"pdf": path, "error": repr(exc)[:300]}
    return {
        "pdf": path,
        "pages": len(document.pages),
        "route": plan.pages[0].route,
        "reason": plan.pages[0].reason,
        "measured": page_measurements(document.pages[0]),
    }


def draw(path: str) -> np.ndarray:
    from complydoc.extraction.page_model import THUMBNAIL, thumbnail

    try:
        return thumbnail(Path(path), 0)
    except Exception:  # an unrenderable page is a blank one to the model
        return np.full((THUMBNAIL, THUMBNAIL), 255, np.uint8)


def main() -> None:
    root, out = sys.argv[1], sys.argv[2]
    files = sorted(str(p) for p in Path(root).rglob("*.pdf"))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(2) as pool, open(f"{out}.pages.jsonl", "w") as fh:
        for row in pool.map(describe, files, chunksize=8):
            fh.write(json.dumps(row) + "\n")
    with ProcessPoolExecutor(2) as pool:
        images = list(pool.map(draw, files, chunksize=8))
    np.savez_compressed(f"{out}.thumbs.npz", names=np.array(files), images=np.stack(images))


if __name__ == "__main__":
    main()
