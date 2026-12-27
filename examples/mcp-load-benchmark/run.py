"""Load-test `complydoc mcp --folder <dir>` across folders of thousands of documents.

Generates deterministic synthetic PDF and DOCX corpora by reusing
`examples/scale-benchmark/make_corpus.py`, spawns `complydoc mcp` over stdio,
and measures startup time, cold/warm p50/p95 tool latencies, pipelined burst
latency, RSS memory growth, and 60-second client timeout hits.

No extra dependencies beyond complydoc itself (pure stdlib JSON-RPC client).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SCALE_CORPUS = HERE.parent / "scale-benchmark" / "make_corpus.py"
TIMEOUT_THRESHOLD_S = 60.0


def _load_make_corpus() -> Any:
    spec = importlib.util.spec_from_file_location("scale_make_corpus", SCALE_CORPUS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _read_rss_mb(pid: int) -> float | None:
    """Read resident set size (MiB) from /proc on Linux, or via ps elsewhere."""
    statm = Path(f"/proc/{pid}/status")
    if statm.is_file():
        try:
            for line in statm.read_text(encoding="utf-8").splitlines():
                if line.startswith("VmRSS:"):
                    kb = int(line.split()[1])
                    return round(kb / 1024.0, 2)
        except OSError:
            return None
    try:
        out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)], text=True).strip()
        return round(int(out) / 1024.0, 2) if out else None
    except Exception:
        return None


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    idx = (len(ordered) - 1) * (pct / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(ordered) - 1)
    frac = idx - lo
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * frac, 2)


def _stats_ms(samples_s: list[float]) -> dict[str, Any]:
    ms = [s * 1000.0 for s in samples_s]
    return {
        "n": len(ms),
        "p50_ms": _percentile(ms, 50),
        "p95_ms": _percentile(ms, 95),
        "max_ms": round(max(ms), 2) if ms else 0.0,
        "over_60s": sum(1 for s in samples_s if s > TIMEOUT_THRESHOLD_S),
    }


class _MemorySampler:
    def __init__(self, pid: int, interval_s: float = 0.05) -> None:
        self.pid = pid
        self.interval_s = interval_s
        self.peak_mb = 0.0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        rss = _read_rss_mb(self.pid)
        if rss is not None:
            self.peak_mb = max(self.peak_mb, rss)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(self.interval_s):
            rss = _read_rss_mb(self.pid)
            if rss is not None and rss > self.peak_mb:
                self.peak_mb = rss

    def stop(self) -> float:
        self._stop.set()
        self._thread.join(timeout=2.0)
        return round(self.peak_mb, 2)


class _McpClient:
    def __init__(self, folder: Path) -> None:
        exe = shutil.which("complydoc")
        cmd = (
            [exe, "mcp", "--folder", str(folder)]
            if exe
            else [
                sys.executable,
                "-m",
                "complydoc",
                "mcp",
                "--folder",
                str(folder),
            ]
        )
        self.t_spawn = time.perf_counter()
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self._next_id = 0
        self._sampler = _MemorySampler(self.proc.pid)
        self._sampler.start()

    def _send(self, payload: dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def _recv(self) -> dict[str, Any]:
        assert self.proc.stdout is not None
        line = self.proc.stdout.readline()
        if not line:
            stderr = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"MCP server closed stdout unexpectedly. stderr={stderr[:500]}")
        return json.loads(line)

    def initialize(self) -> float:
        self._next_id += 1
        req_id = self._next_id
        self._send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "mcp-load-benchmark", "version": "1.0"},
                },
            }
        )
        resp = self._recv()
        if resp.get("id") != req_id or "error" in resp:
            raise RuntimeError(f"initialize failed: {resp}")
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return time.perf_counter() - self.t_spawn

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> tuple[float, bool]:
        self._next_id += 1
        req_id = self._next_id
        t0 = time.perf_counter()
        self._send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            }
        )
        resp = self._recv()
        elapsed = time.perf_counter() - t0
        if resp.get("id") != req_id or "error" in resp:
            raise RuntimeError(f"tool {name} failed: {resp}")
        return elapsed, bool(resp.get("result", {}).get("isError", False))

    def call_text(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        self._next_id += 1
        req_id = self._next_id
        self._send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments or {}},
            }
        )
        resp = self._recv()
        if resp.get("id") != req_id or "error" in resp:
            raise RuntimeError(f"tool {name} failed: {resp}")
        content = resp.get("result", {}).get("content", [])
        return content[0]["text"] if content else ""

    def pipeline_burst(self, calls: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
        """Write all requests back-to-back without waiting, then drain responses."""
        ids: list[int] = []
        t0 = time.perf_counter()
        for name, args in calls:
            self._next_id += 1
            req_id = self._next_id
            ids.append(req_id)
            self._send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": args},
                }
            )
        latencies: list[float] = []
        for _ in ids:
            self._recv()
            latencies.append(time.perf_counter() - t0)
        return {
            "requests": len(ids),
            "total_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "completion_order_p50_ms": _percentile([x * 1000.0 for x in latencies], 50),
            "completion_order_p95_ms": _percentile([x * 1000.0 for x in latencies], 95),
        }

    def rss_mb(self) -> float | None:
        return _read_rss_mb(self.proc.pid)

    def close(self) -> float:
        peak = self._sampler.stop()
        if self.proc.stdin:
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        return peak


def _pick_sample_docs(client: _McpClient, n_docs: int) -> list[str]:
    """Grab real document names from page 1 and a later page."""
    lines = [
        line.strip()
        for line in client.call_text("list_documents", {"page": 1}).splitlines()
        if line.strip() and not line.startswith("…")
    ]
    sample = lines[:8]
    mid_page = max(1, (n_docs // 50) // 2)
    if mid_page > 1:
        more = [
            line.strip()
            for line in client.call_text("list_documents", {"page": mid_page}).splitlines()
            if line.strip() and not line.startswith("…")
        ]
        sample += more[:4]
    return sample[:10]


def bench_size(n_docs: int, seed: int, root: Path, skip_heavy: bool) -> dict[str, Any]:
    make_corpus = _load_make_corpus()
    corpus_dir = root / f"docs_{n_docs}"
    t_gen = time.perf_counter()
    corpus_info = make_corpus.make_corpus(corpus_dir, n_docs, seed)
    gen_s = time.perf_counter() - t_gen
    size_bytes = int(corpus_info["bytes"])
    sha256 = str(corpus_info["sha256"])

    client = _McpClient(corpus_dir)
    try:
        startup_s = client.initialize()
        rss_startup = client.rss_mb()

        # 1. list_documents across multiple pages (cold then warm)
        max_page = max(1, (n_docs + 49) // 50)
        pages = sorted({1, 2, min(5, max_page), min(10, max_page), max_page})
        list_cold = [client.call_tool("list_documents", {"page": p})[0] for p in pages]
        list_warm = [client.call_tool("list_documents", {"page": p})[0] for p in pages]
        rss_after_list = client.rss_mb()

        # Pick real document names for check_document / open_document
        sample_docs = _pick_sample_docs(client, n_docs)

        # 2. check_document (cold on unique docs, then warm repeat on same docs)
        check_doc_cold = [client.call_tool("check_document", {"path": d})[0] for d in sample_docs]
        check_doc_warm = [client.call_tool("check_document", {"path": d})[0] for d in sample_docs]

        # 3. open_document (warm since check_document already read them, plus fresh cold docs)
        open_doc_after_check = [
            client.call_tool("open_document", {"path": d})[0] for d in sample_docs
        ]
        # Fresh page for genuinely cold open_document calls
        last_page_lines = [
            line.strip()
            for line in client.call_text("list_documents", {"page": max_page}).splitlines()
            if line.strip() and not line.startswith("…")
        ]
        cold_open_docs = [d for d in last_page_lines[:5] if d not in sample_docs]
        open_doc_cold = [client.call_tool("open_document", {"path": d})[0] for d in cold_open_docs]
        open_doc_warm = [client.call_tool("open_document", {"path": d})[0] for d in cold_open_docs]

        # 4. search_documents and check_folder (both cap at MAX_FOLDER=200 in server.py)
        if skip_heavy:
            search_res: dict[str, Any] = {"skipped": True}
            folder_res: dict[str, Any] = {"skipped": True}
            rss_after_folder = client.rss_mb()
        else:
            s_cold, _ = client.call_tool("search_documents", {"query": "invoice"})
            s_warm, _ = client.call_tool("search_documents", {"query": "invoice"})
            search_res = {
                "cold": _stats_ms([s_cold]),
                "warm": _stats_ms([s_warm]),
            }
            cf_cold, _ = client.call_tool("check_folder", {})
            cf_warm, _ = client.call_tool("check_folder", {})
            folder_res = {
                "cold": _stats_ms([cf_cold]),
                "warm": _stats_ms([cf_warm]),
            }
            rss_after_folder = client.rss_mb()

        # 5. Pipelined burst (concurrent client writes against single-threaded stdio loop)
        burst_calls: list[tuple[str, dict[str, Any]]] = [
            ("list_documents", {"page": 1}),
            ("list_documents", {"page": max_page}),
            ("check_document", {"path": sample_docs[0]}),
            ("open_document", {"path": sample_docs[1]}),
            ("list_documents", {"page": min(5, max_page)}),
        ]
        burst = client.pipeline_burst(burst_calls)
    finally:
        peak_rss_mb = client.close()

    return {
        "documents": n_docs,
        "corpus_mb": round(size_bytes / 1_000_000, 2),
        "corpus_sha256": sha256,
        "gen_seconds": round(gen_s, 2),
        "startup_ms": round(startup_s * 1000.0, 2),
        "memory_mb": {
            "after_startup": rss_startup,
            "after_list": rss_after_list,
            "after_check_folder": rss_after_folder,
            "peak_rss": peak_rss_mb,
        },
        "tools": {
            "list_documents": {
                "pages": pages,
                "cold": _stats_ms(list_cold),
                "warm": _stats_ms(list_warm),
            },
            "check_document": {
                "cold": _stats_ms(check_doc_cold),
                "warm": _stats_ms(check_doc_warm),
            },
            "open_document": {
                "cold": _stats_ms(open_doc_cold),
                "warm": _stats_ms(open_doc_warm),
                "after_check": _stats_ms(open_doc_after_check),
            },
            "search_documents": search_res,
            "check_folder": folder_res,
        },
        "pipeline_burst": burst,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sizes",
        default="1000,5000,10000",
        help="Comma-separated document counts (default: 1000,5000,10000).",
    )
    parser.add_argument("--seed", type=int, default=0, help="Corpus generator seed.")
    parser.add_argument(
        "--skip-heavy",
        action="store_true",
        help="Skip search_documents and check_folder for quick smoke checks.",
    )
    args = parser.parse_args()
    sizes = [int(s.strip()) for s in args.sizes.split(",") if s.strip()]

    import complydoc

    env = {
        "complydoc": complydoc.__version__,
        "python": platform.python_version(),
        "os": platform.platform(),
        "cpus": os.cpu_count(),
    }

    results = []
    with tempfile.TemporaryDirectory(prefix="complydoc-mcp-bench-") as tmp:
        root = Path(tmp)
        for n_docs in sizes:
            print(f"Benchmarking N={n_docs}...", file=sys.stderr, flush=True)
            results.append(bench_size(n_docs, args.seed, root, args.skip_heavy))

    payload = {
        "format": 1,
        "seed": args.seed,
        "timeout_threshold_s": TIMEOUT_THRESHOLD_S,
        "environment": env,
        "results": results,
    }
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
