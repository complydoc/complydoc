"""Turn a batch of document decisions into a CSV review queue.

Each document is loaded with cd.load and only its decision is kept: the
verdict for a document that needs a second look, or read_error for one that
could not be opened. Ready documents are left out. No document text, path,
file name or exception message is written, so the CSV can be shared without
the documents.

Run from the root of a checkout and save the output as a spreadsheet:

    python docs/examples/review_queue.py > review_queue.csv

Sample output:

    document_id,decision
    DOC-001,read_error
    DOC-003,stop
"""

import csv
import sys

import complydoc as cd

# A fixed demo list. The missing file comes first to show that the run goes on.
DOCUMENTS = [
    ("DOC-001", "examples/does-not-exist.pdf"),
    ("DOC-002", "Invoice total: EUR 147.25. Payment due in fourteen days."),
    ("DOC-003", "examples/hidden_clause.pdf"),
]

writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["document_id", "decision"])

for document_id, source in DOCUMENTS:
    try:
        doc = cd.load(source)
    except FileNotFoundError:
        writer.writerow([document_id, "read_error"])
        continue
    if doc.verdict != "ready":
        writer.writerow([document_id, doc.verdict])
