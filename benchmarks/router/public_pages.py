"""Public pages with known text, to learn how much of a page its text layer carries.

    python benchmarks/router/public_pages.py --out work/public

Downloads part of two public datasets, then describes every page the way `pages.py` does and
compares its text layer with the page's known text:

- DocLayNet v1.2 (CDLA-Permissive-1.0): single-page PDFs from reports, manuals, papers, laws,
  patents and tenders, with the text of every cell.
- olmOCR-mix 1025 (ODC-BY): pages of PDFs from the open web with a careful transcription.

Writes `<out>.jsonl`: per page its measurements, the rules' route and `text_f1`, the word F1 of
the text layer against the known text. Takes about two hours on four cores.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

DOCLAYNET = "docling-project/DocLayNet-v1.2"
DOCLAYNET_SHARDS = [f"data/train-{n:05d}-of-00072.parquet" for n in range(72) if n % 9 < 2]
OLMOCR_MIX = "allenai/olmOCR-mix-1025"
OLMOCR_TARBALLS = [f"pdf_tarballs/00_documents_train_{n:05d}.tar.gz" for n in range(12)]


def word_f1(layer: str, truth: str) -> float:
    a = Counter(re.findall(r"\w+", layer.lower()))
    b = Counter(re.findall(r"\w+", truth.lower()))
    if not a and not b:
        return 1.0
    common = sum((a & b).values())
    if not common:
        return 0.0
    precision, recall = common / sum(a.values()), common / sum(b.values())
    return 2 * precision * recall / (precision + recall)


def describe(path: str, truth: str, document: str) -> dict | None:
    from complydoc.config.schema import RoutingConfig
    from complydoc.extraction.page_model import page_measurements
    from complydoc.extraction.routing import plan_routes
    from complydoc.ingest.base import IngestOptions
    from complydoc.ingest.pdf import PdfLoader

    try:
        loaded = PdfLoader().load(Path(path), IngestOptions())
        route = plan_routes(loaded, RoutingConfig()).pages[0].route
    except Exception:  # a page the loader cannot open is left out
        return None
    page = loaded.pages[0]
    return {
        "document": document,
        "route": route,
        "measured": page_measurements(page),
        "text_f1": word_f1(page.text, truth),
    }


def doclaynet_page(row: dict) -> dict | None:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
        fh.write(row["pdf"])
        fh.flush()
        truth = " ".join(cell["text"] for cells in row["pdf_cells"] for cell in cells)
        return describe(fh.name, truth, row["metadata"]["original_filename"])


def olmocr_page(item: tuple[str, str, str]) -> dict | None:
    return describe(*item)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("work/public"))
    parser.add_argument("--data", type=Path, default=Path("public-data"))
    args = parser.parse_args()
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    def fetch(repo: str, name: str) -> str:
        return hf_hub_download(repo, name, repo_type="dataset", local_dir=args.data / repo)

    with ProcessPoolExecutor(4) as pool, open(f"{args.out}.jsonl", "w") as out:
        for shard in DOCLAYNET_SHARDS:
            table = pq.read_table(fetch(DOCLAYNET, shard), columns=["pdf_cells", "metadata", "pdf"])
            for row in pool.map(doclaynet_page, table.to_pylist(), chunksize=8):
                if row:
                    out.write(json.dumps(row) + "\n")

        columns = ["id", "natural_text"]
        texts = pq.read_table(fetch(OLMOCR_MIX, "00_documents_train.parquet"), columns=columns)
        truth = {r["id"]: r["natural_text"] or "" for r in texts.to_pylist()}
        pdfs = args.data / "olmocr-pdfs"
        for tarball in OLMOCR_TARBALLS:
            with tarfile.open(fetch(OLMOCR_MIX, tarball)) as archive:
                archive.extractall(pdfs, filter="data")
        items = [
            (str(path), truth[key], key.rsplit("-", 1)[0])
            for path in sorted(pdfs.rglob("*.pdf"))
            if (key := str(path.relative_to(pdfs))[:-4]) in truth
        ]
        for row in pool.map(olmocr_page, items, chunksize=16):
            if row:
                out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
