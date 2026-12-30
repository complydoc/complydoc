# Mask personal data in a PDF before ChatGPT or Claude

To stop personal data in a PDF from reaching ChatGPT, Claude or another AI, mask it on your own
computer and send the masked text instead of the file. complydoc does that with one call. It is
open source, and nothing is uploaded.

```bash
pip install complydoc
```

```python title="mask_pdf.py"
--8<-- "examples/mask_pdf.py"
```

On the sample employee record, the model gets this:

```text
Date of birth: [#1 Date of birth ••/••/1985]
National Insurance number: [#2 National Insurance number •••••••••]
IBAN: [#10 IBAN •••• •••• •••• •••• ••54 32]
Card on file: [#11 Payment card number •••• •••• •••• 1111]
```

The label stays, so the model can still say "the IBAN is on page 1" without knowing it. Leave
out `numbered=True` for plain dots.

## Names need a model

IBANs, card numbers, national IDs, emails and phone numbers are masked by the default install.
Names of people and companies have no fixed shape, so they need a name model, downloaded once
and run on your machine:

```bash
pip install "complydoc[multilingual-names]"
complydoc download-model veil-mini
```

Without it, `doc.unscanned` contains `person_name` and `doc.summary()` says so. Check it before
you send anything with names in it.

## Without writing code

- **Claude, Cursor, Codex and other assistants**: connect complydoc once and the assistant opens
  your documents already masked. `uvx complydoc mcp --folder ~/Documents/Contracts`, then see
  [Connect an assistant](assistant-mcp.md).
- **A masked copy of a file**: `complydoc clean contract.docx --out clean/` writes a Word, Excel,
  PowerPoint, HTML, email or text copy. For a PDF it removes the metadata but cannot rewrite the
  page, so send the text from `cd.load` instead. [Safe copies](clean.md) says why.

## Scanned PDFs

A scan has no text to mask until it is read. `pip install "complydoc[ocr]"` adds local OCR on
Python 3.11 and 3.12. If a page could not be read, `doc.unread` names it.

## What to check yourself

A black box drawn over text in a PDF hides it from you and not from a model: the words are still
in the file. Masking the text avoids that, but it is only as good as detection, and no detector
finds everything. Read the masked text before you send it when a mistake would matter. The
measured results, misses included, are in [Detection accuracy](../explanation/accuracy.md).
