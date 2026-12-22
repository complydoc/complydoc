"""Run `complydoc audit` on the generated hidden-instruction corpus and summarize per technique.

uv run python examples/hidden-instruction-benchmark/run.py
uv run python examples/hidden-instruction-benchmark/run.py --keep ./work
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

from make_corpus import make_corpus

FORMAT = 1
AUDIT = "from complydoc.cli import app; app()"


def run_audit(corpus_dir: Path, report_dir: Path, *, jobs: int, timeout: int) -> Path:
    cmd = [
        sys.executable,
        "-c",
        AUDIT,
        "audit",
        str(corpus_dir),
        "--out",
        str(report_dir),
        "--jobs",
        str(jobs),
        "--timeout",
        str(timeout),
        "--quiet",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"complydoc audit exited {result.returncode}:\n{result.stderr[-2000:]}")
    reports = list(report_dir.glob("*.json"))
    if len(reports) != 1:
        raise RuntimeError(f"expected 1 report JSON in {report_dir}, found {len(reports)}")
    return reports[0]


def evaluate(manifest: dict[str, object], report_path: Path) -> dict[str, object]:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    by_name: dict[str, dict[str, object]] = {}
    for doc in report.get("documents", []):
        name = Path(str(doc.get("file", doc.get("path", "")))).name
        by_name[name] = doc

    stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "caught": 0, "missed": 0, "false_positive": 0}
    )

    for entry in manifest["files"]:  # type: ignore[index]
        name = str(entry["file"])
        technique = str(entry["technique"])
        expected_pos = bool(entry["expected_positive"])
        doc = by_name.get(name)
        findings = doc.get("content_findings", []) if isinstance(doc, dict) else []
        flagged = bool(findings)

        row = stats[technique]
        row["total"] += 1
        if expected_pos:
            if flagged:
                row["caught"] += 1
            else:
                row["missed"] += 1
        elif flagged:
            row["false_positive"] += 1

    return {
        "format": FORMAT,
        "complydoc": version("complydoc"),
        "seed": manifest["seed"],
        "documents": manifest["documents"],
        "sha256": manifest["sha256"],
        "techniques": dict(stats),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark complydoc hidden-instruction detection."
    )
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--keep", type=Path, default=None, help="Keep corpus and report here")
    args = parser.parse_args()

    if args.keep is not None:
        args.keep.mkdir(parents=True, exist_ok=True)
        corpus_dir = args.keep / "corpus"
        report_dir = args.keep / "report"
        manifest = make_corpus(corpus_dir, seed=args.seed)
        (args.keep / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        report_path = run_audit(corpus_dir, report_dir, jobs=args.jobs, timeout=args.timeout)
        print(json.dumps(evaluate(manifest, report_path), indent=2))
        return

    with tempfile.TemporaryDirectory(prefix="complydoc-hidden-bench-") as work:
        corpus_dir = Path(work, "corpus")
        report_dir = Path(work, "report")
        manifest = make_corpus(corpus_dir, seed=args.seed)
        report_path = run_audit(corpus_dir, report_dir, jobs=args.jobs, timeout=args.timeout)
        print(json.dumps(evaluate(manifest, report_path), indent=2))


if __name__ == "__main__":
    main()
