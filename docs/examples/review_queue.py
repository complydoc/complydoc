"""Turn a batch of document decisions into a review queue for a spreadsheet.

Each document is loaded with `cd.load`. Documents whose verdict is `ready` are left
out. Every other document is written as one CSV row with its fixed ID and its decision:
the verdict, or `read_error` when the file cannot be read. No document text, path,
file name or exception message reaches the output, so the queue can be shared without
sharing the documents.

Run it from the repository root and redirect the output to a file:

    python docs/examples/review_queue.py > review_queue.csv

The output for the demo list looks like this:

    document_id,decision
    DOC-001,read_error
    DOC-002,stop
"""

import csv
import sys
from pathlib import Path

import complydoc as cd

ROOT = Path(__file__).resolve().parents[2]

# A fixed demo list: (document ID, input). The missing file comes first to show
# that processing carries on after a read error.
DOCUMENTS = [
    ("DOC-001", str(ROOT / "docs" / "examples" / "no-such-document.pdf")),
    ("DOC-002", str(ROOT / "examples" / "hidden_clause.pdf")),
    ("DOC-003", "Please keep this plain sentence for the next meeting."),
]


def decide(source: str) -> str | None:
    """Return the verdict for a document, or None when it is ready."""
    try:
        doc = cd.load(source)
    except FileNotFoundError:
        return "read_error"
    return None if doc.verdict == "ready" else doc.verdict


def build_rows() -> list[dict[str, str]]:
    rows = []
    for document_id, source in DOCUMENTS:
        decision = decide(source)
        if decision is not None:
            rows.append({"document_id": document_id, "decision": decision})
    return rows


def main() -> None:
    writer = csv.DictWriter(sys.stdout, fieldnames=["document_id", "decision"])
    writer.writeheader()
    writer.writerows(build_rows())


if __name__ == "__main__":
    main()
