"""Time `complydoc audit` on a generated folder, and print the result as JSON.

    uv run python examples/scale-benchmark/run.py --documents 1000

Only the JSON goes to standard output; progress goes to standard error. README.md says
what each field is and how to compare two runs.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path

import psutil
from make_corpus import make_corpus

FORMAT = 1
"""Raised when a field changes meaning, so that two runs are not compared by mistake."""
SAMPLE_SECONDS = 0.05
AUDIT = "from complydoc.cli import app; app()"


def memory_of(process: psutil.Process) -> int:
    """Resident memory of a process and everything it started, in bytes."""
    total = 0
    try:
        members = [process, *process.children(recursive=True)]
    except psutil.NoSuchProcess:
        return 0
    for member in members:
        try:
            total += member.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue  # It ended between being listed and being read.
    return total


def run_audit(folder: Path, out: Path, jobs: int) -> tuple[float, int]:
    """Audit the folder in a process of its own: seconds taken and peak memory."""
    command = [sys.executable, "-c", AUDIT, "audit", str(folder), "--out", str(out)]
    command += ["--jobs", str(jobs), "--no-ocr", "--quiet"]
    # To a file rather than a pipe, which would block the audit once it filled.
    with tempfile.TemporaryFile() as log:
        started = time.perf_counter()
        audit = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        process, peak = psutil.Process(audit.pid), 0
        while True:
            peak = max(peak, memory_of(process))
            try:
                audit.wait(SAMPLE_SECONDS)
                break
            except subprocess.TimeoutExpired:
                continue
        seconds = time.perf_counter() - started
        if audit.returncode:
            log.seek(0)
            output = log.read().decode(errors="replace")[-2000:]
            raise RuntimeError(f"the audit exited with {audit.returncode}:\n{output}")
    return seconds, peak


def documents_in(out: Path) -> int:
    """How many documents the report holds, so a run that skipped some is not read as fast."""
    [report] = out.glob("*.json")
    return len(json.loads(report.read_text(encoding="utf-8"))["documents"])


def benchmark(documents: int, seed: int, jobs: int) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="complydoc-scale-") as work:
        folder, out = Path(work, "corpus"), Path(work, "report")
        print(f"Writing {documents} documents", file=sys.stderr)
        corpus = make_corpus(folder, documents, seed)
        print("Auditing", file=sys.stderr)
        seconds, peak = run_audit(folder, out, jobs)
        audited = documents_in(out)
        if audited != documents:
            raise RuntimeError(f"{audited} of {documents} documents are in the report")
        report_bytes = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    return {
        "format": FORMAT,
        "corpus": corpus,
        "jobs": jobs,
        "seconds": round(seconds, 2),
        "documents_per_second": round(documents / seconds, 2),
        "peak_memory_mb": round(peak / 1e6, 1),
        "report_mb": round(report_bytes / 1e6, 2),
        "environment": {
            "complydoc": version("complydoc"),
            "python": platform.python_version(),
            "system": f"{platform.system()} {platform.machine()}",
            "cpus": os.cpu_count(),
            "memory_gb": round(psutil.virtual_memory().total / 1e9, 1),
            "spacy": version("spacy") if find_spec("spacy") else None,
        },
    }


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Time complydoc audit on a generated folder.")
    parser.add_argument("--documents", type=positive, default=1000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=0, help="as in complydoc audit; 0 is automatic")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.documents, args.seed, args.jobs), indent=2))


if __name__ == "__main__":
    main()
