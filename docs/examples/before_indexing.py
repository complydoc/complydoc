"""Keep documents with a stop verdict out of a RAG index."""

import complydoc as cd

invoice = cd.load("Invoice total: EUR 147.25. Payment due in fourteen days.")
contract = cd.load("examples/hidden_clause.pdf")

index = []
for document_id, doc in [("invoice", invoice), ("contract", contract)]:
    # This example chooses to index only documents with a ready verdict.
    if doc.verdict == "ready":
        # Replace this append with your real index or vector store call.
        index.append((document_id, doc.text))
        print(f"{document_id}: {doc.verdict} (indexed)")
    else:
        print(f"{document_id}: {doc.verdict} (skipped)")

assert contract.verdict == "stop"
assert index == [("invoice", invoice.text)]
