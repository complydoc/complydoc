"""Fetch ParseBench 2, the outputs its leaderboard publishes, and score each reader page by page.

    python benchmarks/router/fetch.py --parsebench ../ParseBench

`--parsebench` is a checkout of https://github.com/run-llama/ParseBench with `uv sync --extra
liteparse --extra local --extra llamaparse --extra reducto` done. Nothing here calls a parsing
service: every reader except LiteParse is read from the outputs published in
`llamaindex/ParseBench-2-results`, and LiteParse runs locally.

Scoring a reader takes a few minutes. Its results land where ParseBench writes them,
`output/parsebench-2/<subset>/<reader>/_evaluation_results.csv`, which `study.py` reads.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

# The readers the study routes between, as named in ParseBench-2-results.
READERS = [
    "openai_gpt_6_luna_reasoning_low_parse_with_layout",
    "muse_ember_1_0_reasoning_low_parse_with_layout_file",
    "reducto_r1_mini",
    "datalab_balanced",
    "google_gemini_3_flash_thinking_minimal_parse_with_layout_file",
    "llamaparse_cost_effective",
    "llamaparse_agentic",
    "llamaparse_agentic_plus",
]
TEXT_LAYER = "liteparse_markdown"
SUBSETS = [
    "text", "headings", "strikeout", "underline", "tables", "complex_table_headers",
    "financial_tables", "insurance_filing_tables", "dense_tables", "charts", "layout",
    "forms", "fillable_forms",
]  # fmt: skip


def download(results_dir: Path) -> None:
    from huggingface_hub import snapshot_download

    # Xet transfers stall behind some proxies; plain HTTP does not.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    snapshot_download(
        "llamaindex/ParseBench-2-results",
        repo_type="dataset",
        local_dir=results_dir,
        allow_patterns=[f"results/{reader}/*" for reader in READERS] + ["pipelines.jsonl"],
    )


def explode(results_dir: Path, output_root: Path) -> None:
    """Write each published record where `parse-bench run --skip_inference` looks for it."""
    for reader in READERS:
        for subset in SUBSETS:
            source = results_dir / "results" / reader / f"{subset}.jsonl"
            if not source.exists():
                continue
            target = output_root / subset / reader
            target.mkdir(parents=True, exist_ok=True)
            for line in source.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                stem = record["request"]["example_id"].partition("/")[2]
                (target / f"{stem}.result.json").write_text(
                    json.dumps(record, ensure_ascii=False), encoding="utf-8"
                )
            metadata = {
                "pipeline": {
                    "pipeline_name": reader,
                    "provider_name": reader,
                    "product_type": "parse",
                    "config": {},
                },
                "source": "published results, llamaindex/ParseBench-2-results",
            }
            (target / "_metadata.json").write_text(json.dumps(metadata, indent=2))


def score(parsebench: Path, reader: str, *, inference: bool) -> None:
    command = ["uv", "run", "parse-bench", "run", reader, "--dataset", "parsebench-2"]
    command += ["--max_concurrent", "2"] if inference else ["--skip_inference"]
    subprocess.run(command, cwd=parsebench, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--parsebench", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("pb2-results"))
    args = parser.parse_args()

    download(args.results)
    explode(args.results, args.parsebench / "output" / "parsebench-2")
    score(args.parsebench, TEXT_LAYER, inference=True)
    for reader in READERS:
        score(args.parsebench, reader, inference=False)


if __name__ == "__main__":
    main()
