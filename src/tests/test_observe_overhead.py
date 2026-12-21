"""The overhead benchmark runs, and measures an observed pipeline rather than an empty one."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("langchain_core")
pytest.importorskip("langchain_text_splitters")

SCRIPT = Path(__file__).resolve().parents[2] / "examples" / "observe-overhead" / "run.py"


def test_every_setting_is_measured_on_the_same_pipeline():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--documents", "4", "--repeats", "1", "--json"],
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    plain, *observed = json.loads(result.stdout)["results"]["4"].values()
    assert len(observed) == 4
    assert plain["steps"] == plain["trace_mb"] == 0
    for run in observed:
        # A step for each file's loader, and at least a splitter and a store.
        assert run["steps"] >= 4 + 2
        assert run["trace_mb"] > 0
        assert run["chunks"] == plain["chunks"] > 0
