"""Load files for RAG and keep out the ones that try to instruct the model."""

import complydoc as cd

index = []
for path in [
    "src/complydoc/sample/supplier-list.docx",
    "src/complydoc/sample/financial-summary.pdf",
    "examples/hidden_clause.pdf",
]:
    doc = cd.load(path)
    if doc.instruction or doc.verdict == "unread":
        print("kept out:", path, "-", doc.summary())
        continue
    index.extend(doc.pages)  # or doc.langchain(), doc.llamaindex()
    print("loaded:", path, "-", doc.summary())

assert len(index) == 2
