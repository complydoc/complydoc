"""Check page routing on olmOCR-bench, which none of the models trains on.

    python benchmarks/router/olmocr.py text ../olmOCR-bench/bench_data/pdfs work/olmo-text
    python benchmarks/router/olmocr.py score ../olmOCR-bench/bench_data work/olmo-text \
        work/text.jsonl
    python benchmarks/router/olmocr.py score ../olmOCR-bench/bench_data <reader> work/<reader>.jsonl
    python benchmarks/router/pages.py ../olmOCR-bench/bench_data/pdfs work/olmo
    python benchmarks/router/olmocr.py check work text.jsonl GLM-OCR=glm.jsonl

[olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench) (Ai2, ODC-BY) checks each
page's output with unit tests: a sentence present, two in the right order, a table cell beside
its neighbour, a formula that renders the same. `text` writes the text layer through LiteParse
without OCR (needs `liteparse`); vision readers' outputs are the ones published in
[staghado/olmocr-bench-results](https://huggingface.co/datasets/staghado/olmocr-bench-results).
`score` runs olmOCR-bench's own tests on a folder of outputs (needs `olmocr[bench]`, and a
Chromium for the formula tests). `check` routes every page between the text layer and a vision
reader and scores the result as olmOCR-bench does: the mean over categories of the tests passed.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from complydoc.extraction.page_model import TextOrVision, measured_vector


def text(pdfs: Path, out: Path) -> None:
    from liteparse import LiteParse

    parser = LiteParse(quiet=True, num_workers=1, output_format="markdown", ocr_enabled=False)
    for pdf in sorted(pdfs.rglob("*.pdf")):
        target = out / f"{pdf.relative_to(pdfs).with_suffix('')}_pg1_repeat1.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            result = parser.parse(str(pdf))
            written = result.text or ""
        except Exception:  # a file LiteParse cannot read gives no text, as for a reader
            written = ""
        target.write_text(written)


def score(bench: Path, outputs: Path, out: Path) -> None:
    from olmocr.bench.tests import load_tests

    with out.open("w") as fh:
        for tests in sorted(bench.glob("*.jsonl")):
            for test in load_tests(str(tests)):
                md = outputs / f"{test.pdf[:-4]}_pg{test.page}_repeat1.md"
                try:
                    passed, _ = test.run(md.read_text() if md.exists() else "")
                except Exception:  # a formula that cannot render fails, as in olmOCR-bench
                    passed = False
                row = {"pdf": test.pdf, "category": tests.stem, "passed": bool(passed)}
                fh.write(json.dumps(row) + "\n")


def check(work: Path, text_tests: str, readers: list[str]) -> None:
    def per_page(name: str) -> tuple[dict, dict]:
        passed, category = defaultdict(int), {}
        for line in (work / name).read_text().splitlines():
            test = json.loads(line)
            passed[test["pdf"]] += test["passed"]
            category[test["pdf"]] = test["category"]
        return passed, category

    text_passed, category = per_page(text_tests)
    tests_in = defaultdict(int)
    for line in (work / text_tests).read_text().splitlines():
        tests_in[json.loads(line)["category"]] += 1
    rows = {}
    for line in (work / "olmo.pages.jsonl").read_text().splitlines():
        row = json.loads(line)
        rows[row["pdf"].split("/pdfs/", 1)[1]] = row
    keys = [k for k in sorted(rows) if "error" not in rows[k] and k in category]

    def utility(passed: dict) -> np.ndarray:
        return np.array([passed[k] / tests_in[category[k]] / len(tests_in) * 100 for k in keys])

    model = TextOrVision.load()
    scored = [model.predict(measured_vector(rows[k]["measured"], rows[k]["route"])) for k in keys]
    score_ = np.array([s for _, _, s in scored])
    rules = np.array([rows[k]["route"] == "vision" for k in keys])
    layout = ("a table", "mostly picture")
    forced = rules & np.array([not rows[k]["reason"].startswith(layout) for k in keys])
    ranked = np.zeros(len(keys), bool)
    ranked[np.argsort(-score_)[: round(rules.mean() * len(keys))]] = True
    base = utility(text_passed)
    print(f"{len(keys)} pages, text layer only {base.sum():.1f}")
    for spec in readers:
        label, name = spec.split("=")
        vision = utility(per_page(name)[0])

        def run(sent: np.ndarray, vision: np.ndarray = vision) -> str:
            return f"{np.where(sent, vision, base).sum():.1f} ({sent.mean():.0%} to vision)"

        print(f"{label}: every page {vision.sum():.1f}; rules {run(rules)}")
        print(f"  model at the rules' share {run(ranked)}")
        for pct in (20, 30, 40):
            sent = (score_ > model.threshold(pct)) | forced
            random = base.sum() + sent.mean() * (vision - base).sum()
            print(f"  model_vision_pct {pct}: {run(sent)}, random at that share {random:.1f}")


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    if command == "text":
        text(Path(rest[0]), Path(rest[1]))
    elif command == "score":
        score(Path(rest[0]), Path(rest[1]), Path(rest[2]))
    else:
        check(Path(rest[0]), rest[1], rest[2:])
