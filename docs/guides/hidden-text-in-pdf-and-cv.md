# Detect hidden white text in a PDF, CV or resume

complydoc finds white-on-white text, tiny text and other hidden text in a PDF or Word file, and
says whether it was written as an instruction to an AI. It is open source, runs on your machine
and works on one CV or a folder of them.

```bash
pip install complydoc
```

```python title="hidden_cv.py"
--8<-- "examples/hidden_cv.py"
```

```text
stop
2 hidden passages
written to a model: True
--- page 1 ---
Data analyst, five years in retail.
[hidden text removed]
[hidden text removed]
```

`doc.text` is safe to pass on: the hidden lines are gone. `doc.hidden` counts them, and
`doc.instruction` tells a prompt injection apart from a list of stuffed keywords.

## Check a folder of CVs

```bash
complydoc audit ./cvs
complydoc ui
```

The viewer shows each page with the hidden passage marked, what it says and why it cannot be
seen, so a person can decide. Hidden text is not always a trick: a template can leave some
behind. We suggest asking the candidate before rejecting anyone.

To stop a pipeline instead, `cd.load(path, block=True)` raises an error for a document that held
an instruction to a model.

## What it finds

| Where | Hidden how |
| --- | --- |
| PDF | White or transparent text, invisible text mode, tiny type, text outside the page, text under a filled shape, and instructions under an image |
| Word | White text, hidden text, tiny type |
| Excel | Hidden sheets, rows and columns, white text, cells formatted to show nothing |
| PowerPoint | Hidden slides, shapes off the slide, tiny type |
| HTML, Markdown and email | Hidden elements and comments that read as an instruction |
| Any text | Zero-width characters, Unicode tag characters, reversed text direction |

A PDF page is drawn and compared with its text, so light grey on white is found as well as pure
white. [Hidden content](../explanation/hidden-content.md) explains each check.

## Why a prompt injection scanner is not enough

A scanner that reads plain text judges the words. It can find "ignore previous instructions",
but not a white line of keywords, because nothing in the text says it was white. complydoc looks
at the file first and the words second.

## What it misses

- Text inside pictures, and rotated PDF pages.
- Instructions in a PDF's metadata, form fields or comments, and in Word comments. They are not
  part of the text `cd.load` returns, and they are not reported.
- An unusual phrasing in plain sight. The default install finds instructions by pattern in seven
  languages; [Veil Instructions Mini](veil-instructions-mini.md) adds a local model for the rest.
