"""The review queue example writes only the flagged and unreadable documents as CSV."""

import csv
import io
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "docs" / "examples" / "review_queue.py"


def test_review_queue_rows_and_headers():
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    reader = csv.DictReader(io.StringIO(result.stdout))
    assert reader.fieldnames == ["document_id", "decision"]
    assert list(reader) == [
        {"document_id": "DOC-001", "decision": "read_error"},
        {"document_id": "DOC-002", "decision": "stop"},
    ]
