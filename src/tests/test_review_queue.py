"""The review queue example writes the CSV that its docstring promises."""

from __future__ import annotations

import csv
import io
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "docs" / "examples" / "review_queue.py"


def test_review_queue_writes_exact_headers_and_flagged_rows():
    result = subprocess.run(
        [sys.executable, str(EXAMPLE)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT / "src")},
    )
    assert result.returncode == 0, result.stderr[-2000:]

    reader = csv.DictReader(io.StringIO(result.stdout))
    assert reader.fieldnames == ["document_id", "decision"]
    rows = list(reader)
    assert rows == [
        {"document_id": "DOC-001", "decision": "read_error"},
        {"document_id": "DOC-003", "decision": "stop"},
    ]
    assert "DOC-002" not in result.stdout
    assert "does-not-exist" not in result.stdout
    assert "hidden_clause" not in result.stdout
