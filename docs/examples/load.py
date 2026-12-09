"""One call that gives a document's text safe to hand to a model."""

import complydoc as cd

doc = cd.load("src/complydoc/sample/employee-record.pdf")
print(doc.verdict, "-", doc.summary())
print(doc.text[:300])

# Hand it what another loader returned: the same documents come back, cleaned.
pages = [{"page_content": "Refund to IBAN GB29 NWBK 6016 1331 9268 19.", "metadata": {"page": 1}}]
print(cd.load(pages)[0]["page_content"])
