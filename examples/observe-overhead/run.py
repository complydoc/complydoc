"""Measure what `cd.observe` adds to a LangChain ingestion pipeline.

The pipeline loads N generated text files with a loader each, splits them, embeds the chunks
with a fake model and adds them to an in-memory store. It runs without `cd.observe` and with
it at each `scan` setting, each time in a process of its own. `scan="off"` is also measured
with `extracted_text=False`, since the page text a report keeps is masked, which reads it for
identifiers.

    uv run --group integrations python examples/observe-overhead/run.py --documents 1000

The result is a Markdown table, or JSON with `--json`. Progress goes to standard error.
"""
# requires: langchain_core, langchain_text_splitters

from __future__ import annotations

import argparse
import contextlib
import json
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path
from typing import Any

VARIANTS: dict[str, dict[str, Any] | None] = {
    "without `observe`": None,
    '`scan="off", extracted_text=False`': {"scan": "off", "extracted_text": False},
    '`scan="off"`': {"scan": "off"},
    '`scan="patterns"` (default)': {"scan": "patterns"},
    '`scan="full"`': {"scan": "full"},
}
"""What `cd.observe` is given in each run, or None for a run without it."""
PLAIN = next(iter(VARIANTS))
SENTENCES = (
    "The supplier delivers the services with reasonable skill and care.",
    "Invoices are payable within thirty days of the invoice date.",
    "Either party may end this agreement with ninety days of written notice.",
    "Changes to the scope are agreed in writing before the work starts.",
    "A delay caused by the weather extends the delivery date by the same time.",
    "The parties review the service levels at the end of each quarter.",
    "Records of the work are kept for seven years after the last delivery.",
    "Neither party is liable for indirect loss under this agreement.",
)


def write_documents(folder: Path, documents: int, seed: int = 0) -> None:
    """N text files of about 2,000 characters, one in four with test identifiers."""
    for index in range(documents):
        rng = random.Random(f"{seed}-{index}")  # noqa: S311
        paragraphs = [" ".join(rng.choices(SENTENCES, k=5)) for _ in range(6)]
        if index % 4 == 0:
            phone = f"+44 20 7946 {rng.randint(0, 999):04d}"
            paragraphs.insert(1, f"Phone: {phone}. IBAN: GB29 NWBK 6016 1331 9268 19.")
        text = f"Document {index}\n\n" + "\n\n".join(paragraphs)
        (folder / f"{index:06d}.txt").write_text(text, encoding="utf-8")


def peak_memory() -> int:
    """The most memory this process has held, in bytes."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("others", ctypes.c_size_t * 7),
            ]

        counters = Counters(cb=ctypes.sizeof(Counters))
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        read = kernel32.K32GetProcessMemoryInfo
        read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if not read(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(counters.PeakWorkingSetSize)
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def run_variant(folder: Path, out: Path, variant: str) -> dict[str, float]:
    """Run the pipeline once in this process, and say what it took."""
    # Imported in every variant, so that what is compared is observing and not importing.
    from langchain_core.document_loaders import BaseLoader
    from langchain_core.documents import Document
    from langchain_core.embeddings import DeterministicFakeEmbedding
    from langchain_core.vectorstores import InMemoryVectorStore
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    import complydoc as cd

    class TextFileLoader(BaseLoader):
        def __init__(self, path: Path) -> None:
            self.path = path

        def lazy_load(self) -> Iterator[Document]:
            yield Document(
                self.path.read_text(encoding="utf-8"), metadata={"source": self.path.name}
            )

    options = VARIANTS[variant]
    files = sorted(folder.glob("*.txt"))
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=80)
    store = InMemoryVectorStore(DeterministicFakeEmbedding(size=256))
    observing = (
        contextlib.nullcontext()
        if options is None
        else cd.observe("observe-overhead", out=out, **options)
    )

    started = time.perf_counter()
    with observing as run:
        documents = [document for path in files for document in TextFileLoader(path).load()]
        store.add_documents(splitter.split_documents(documents))
        pipeline = time.perf_counter() - started
    total = time.perf_counter() - started

    if run is not None and (run.error or len(run.report.trace.stages) < len(files)):
        raise RuntimeError(f"the pipeline was not recorded: {run.error or 'steps are missing'}")
    return {
        "seconds": total,
        "pipeline_seconds": pipeline,
        "report_seconds": total - pipeline,
        "peak_memory_mb": peak_memory() / 1e6,
        "trace_mb": sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 1e6,
        "chunks": len(store.store),
        "steps": 0 if run is None else len(run.report.trace.stages),
    }


def measure(documents: int, repeats: int) -> dict[str, dict[str, float]]:
    """The median of each measurement for each variant."""
    runs: dict[str, list[dict[str, float]]] = {variant: [] for variant in VARIANTS}
    with tempfile.TemporaryDirectory(prefix="observe-overhead-") as work:
        folder = Path(work, "documents")
        folder.mkdir()
        write_documents(folder, documents)
        # Read once first: otherwise the first variant alone pays for files not cached yet.
        for path in folder.iterdir():
            path.read_bytes()
        # Alternated, so a machine that slows down does not slow one variant alone.
        for repeat in range(repeats):
            for number, variant in enumerate(VARIANTS):
                print(f"{documents} documents, run {repeat + 1}, {variant}", file=sys.stderr)
                out = Path(work, f"report-{number}-{repeat}")
                out.mkdir()
                command = [sys.executable, __file__, "--child", variant, str(folder), str(out)]
                done = subprocess.run(command, capture_output=True, text=True)
                if done.returncode:
                    raise RuntimeError(f"{variant} failed:\n{done.stderr[-2000:]}")
                runs[variant].append(json.loads(done.stdout.splitlines()[-1]))
    return {
        variant: {key: statistics.median(run[key] for run in measured) for key in measured[0]}
        for variant, measured in runs.items()
    }


def table(documents: int, results: dict[str, dict[str, float]]) -> str:
    plain = results[PLAIN]
    lines = [
        f"{documents:,} documents, {plain['chunks']:,.0f} chunks",
        "",
        "| Run | Total | In the pipeline | Writing the report | Added per document "
        "| Peak memory | Trace on disk | Steps |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for variant, result in results.items():
        added = 1000 * (result["seconds"] - plain["seconds"]) / documents
        lines.append(
            f"| {variant} | {result['seconds']:.2f} s | {result['pipeline_seconds']:.2f} s "
            f"| {result['report_seconds']:.2f} s | {added:.2f} ms "
            f"| {result['peak_memory_mb']:,.0f} MB | {result['trace_mb']:.1f} MB "
            f"| {result['steps']:,.0f} |"
        )
    return "\n".join(lines)


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure what cd.observe adds to a pipeline.")
    parser.add_argument("--documents", type=positive, nargs="+", default=[1000])
    parser.add_argument("--repeats", type=positive, default=3)
    parser.add_argument("--json", action="store_true", help="print JSON in place of a table")
    parser.add_argument("--child", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.child:
        variant, folder, out = args.child
        print(json.dumps(run_variant(Path(folder), Path(out), variant)))
        return
    results = {documents: measure(documents, args.repeats) for documents in args.documents}
    environment = {
        "complydoc": version("complydoc"),
        "langchain-core": version("langchain-core"),
        "python": platform.python_version(),
        "system": f"{platform.system()} {platform.machine()}",
    }
    if args.json:
        print(json.dumps({"environment": environment, "results": results}, indent=2))
        return
    print(", ".join(f"{name} {value}" for name, value in environment.items()))
    for documents, measured in results.items():
        print(f"\n{table(documents, measured)}")


if __name__ == "__main__":
    main()
