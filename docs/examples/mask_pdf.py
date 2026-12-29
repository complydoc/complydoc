"""Mask the personal data in a PDF before ChatGPT or Claude reads it."""

import complydoc as cd

doc = cd.load("src/complydoc/sample/employee-record.pdf", numbered=True)

print(doc.summary())
print(doc.text)  # this is what the model gets

if "person_name" in doc.unscanned:
    print("Names were not looked for: install a name model, below.")

assert "Card on file: [#" in doc.text
