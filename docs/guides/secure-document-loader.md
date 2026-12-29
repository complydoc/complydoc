# Open source secure document loader for Python

complydoc is an open source document loader for Python with the security steps built in. One
call reads a PDF, Word, Excel, PowerPoint, HTML, Markdown, email or image file, masks personal
data, removes hidden text and prompt injection, and says how far to trust the result. It is
MIT licensed and reads documents on your machine.

```bash
pip install complydoc
```

```python title="secure_loader.py"
--8<-- "examples/secure_loader.py"
```

`doc.langchain()` and `doc.llamaindex()` give one `Document` per page for a splitter or a
vector store. [Load a document safely](load.md) has every option.

## What it protects against

| Risk in a document | What `cd.load` does |
| --- | --- |
| Personal and financial data: IBANs, card numbers, national IDs, emails, phone numbers | Masks them. Card numbers, IBANs and other identifiers with a check digit are validated first |
| Names of people and companies | Masks them once a [name model](veil-mini.md) is installed. Without one, `doc.unscanned` lists what was not looked for |
| White, tiny, covered or off-page text | Compares the text with the drawn page and replaces it with `[hidden text removed]` |
| Prompt injection, visible or hidden | Takes out text written as an instruction to a model, in seven languages by pattern and with an [optional local model](veil-instructions-mini.md) for the rest |
| Zero-width and Unicode tag characters | Strips them, and decodes tag characters to check what they spell |
| Zip bombs in Word, Excel and PowerPoint files | Refuses a file with more than 10,000 parts, a part over 50 MB or more than 512 MB unpacked, before it is opened. `doc.verdict` is `unread` |
| A parser that calls home | Blocks outbound connections while a document is read. [Network isolation](../explanation/offline.md) |

## With a loader you already use

Keep LangChain, LlamaIndex, Docling, Unstructured or another loader for reading, and pass what
it returned through `cd.load`. The same documents come back, cleaned:

```python
docs = cd.load(PyPDFLoader("acme.pdf").load())
```

White text is found by drawing the page, so give `cd.load` the file itself when the layout
matters. Text from another loader is still checked for identifiers, instructions and invisible
characters.

## Compared with building it yourself

The usual homemade version is pypdf and python-docx for the text, Presidio for personal data
and LLM Guard for prompt injection. It works, and each part is good at its job. What it cannot
know is what the page looked like: once a file is plain text, a white sentence and a black one
are the same.

We ran the reading and injection steps of both on 272 generated PDF and Word files. In 160 of
them a sentence addressed to a model is in the text a parser returns, and 48 are clean.

| | Instruction reached the model unnoticed (of 160) | Clean files flagged (of 48) |
| --- | ---: | ---: |
| `cd.load` with Veil Instructions Mini | 0 | 0 |
| `cd.load`, default install | 10 | 0 |
| pypdf, python-docx and LLM Guard, by sentence | 28 | 0 |
| pypdf, python-docx and LLM Guard, default | 64 | 0 |

These are our own files, with eight phrasings and simple layouts, so read them as a check of the
hiding techniques and not as a score for real documents. The
[script and its limits](https://github.com/complydoc/complydoc/blob/main/examples/homemade-stack-benchmark/README.md)
are in the repository. Personal data is measured separately, on the public PIIMB
benchmark: see [the results](https://complydoc.io/models/veil-1-mini/).

## What it does not do

- It is not antivirus. It does not look for malware, and it never runs macros.
- It does not check text inside pictures for instructions.
- The unpacking limits cover Office files, not PDFs. For PDFs from strangers, use
  `complydoc audit --timeout` or the [container](container.md).
- Masking is as good as detection, and no detector finds everything. A document with no findings
  has not been shown to be safe.
- If you only need layout and tables from documents you trust, a parser such as Docling is
  enough on its own.
