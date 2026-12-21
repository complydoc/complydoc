# Load a document safely

`cd.load` is one call that gives you a document's text ready to hand to a model: identifiers
masked, and hidden text and text written as instructions to a model taken out.

```python title="load.py"
--8<-- "examples/load.py"
```

It does what [`cd.Gateway`](gateway.md) does, so a document read here and one an assistant
opens through `complydoc mcp` come out the same. Nothing reaches the network unless you give
it a vision model, below.

| Step | What happens |
| --- | --- |
| Read | Each page is read with the cheapest reader that keeps its content: the text layer, or local OCR for a scan. [Routing](routing.md) says which pages need more. |
| Mask | Names, organisations, IBANs and the other [categories](categories.md) are masked, with [Veil 1 Mini](veil-mini.md) once it is downloaded. |
| Take out | Invisible characters are stripped. Hidden passages and text addressed to a model are replaced by `[hidden text removed]`. A sentence written as an instruction takes the rest of its line with it. Phrasing patterns find the text; [Veil Instructions Mini](veil-instructions-mini.md) also reads what the patterns miss, once it is downloaded. |
| Say | `doc.verdict` is `ready`, `careful`, `stop` or `unread`; `doc.summary()` says what was done. |

## What it takes

| Give `load` | You get |
| --- | --- |
| a path | a `GatewayResult`: `text`, and `pages` one by one |
| a string | the text cleaned. A string that is a file name for a file that does not exist raises `FileNotFoundError`, so a typo is not read as text |
| a Docling result or document | its Markdown, cleaned, as a `GatewayResult` |
| a list of LangChain, LlamaIndex or Haystack documents | the same list, each document cleaned, with its type and metadata kept |

`cd.load(path, block=True)` raises `GatewayBlockedError` for a document that held an
instruction to a model, or that nothing could be read from. Other options (`engine`,
`config`, `numbered`) are those of `cd.Gateway`, or pass `gateway=` to reuse one.

## Before indexing documents for RAG

Check `doc.verdict` before adding cleaned text to an index. A document that held a
hidden instruction can still have a `stop` verdict after the instruction has been removed.
This example uses a conservative policy: only documents with a `ready` verdict enter the
index. It uses a Python list in place of a vector store and needs no API key or model service.

```python title="before_indexing.py"
--8<-- "examples/before_indexing.py"
```

Run `python docs/examples/before_indexing.py` from the repository root. Expected output:

```text
invoice: ready (indexed)
contract: stop (skipped)
```

The example asserts that only the invoice and its cleaned text reach the list. Put your
real indexing call inside the `ready` branch to apply the same policy.

## Testing your own invoice parser

A test that only checks that the IBAN is gone also passes when the parser returns nothing.
This one checks that the IBAN is masked and that the amount is still there. It uses
synthetic text and needs no model or API key.

```python title="check_invoice.py"
--8<-- "examples/check_invoice.py"
```

Run `python docs/examples/check_invoice.py` from the repository root. It prints the case
labels and never the text, and exits with status 1 if a case fails:

```text
spaced IBAN: pass
compact IBAN: pass
unchanged spaced input is rejected: pass
unchanged compact input is rejected: pass
empty output is rejected: pass
```

To test your parser, copy `IBAN`, `AMOUNT` and `check` into your test file. Set the two
constants to the values in a synthetic invoice of your own, with the amount written as your
parser returns it, and check the cleaned text:

```python
def test_invoice():
    text = my_parser("synthetic-invoice.pdf")   # your parser, returning a string
    check(cd.load(text).text)
```

## A review queue for a batch

To tell someone which documents need a second look without sharing them, keep only each
document's decision. The example loads a fixed list, leaves out ready documents, and writes
`document_id,decision` as CSV. A missing file is recorded as `read_error`.

```python title="review_queue.py"
--8<-- "examples/review_queue.py"
```

## Before returning text from an agent tool

A document-reading tool should clean a document before returning its text to an agent. Use
`block=True` when a hidden instruction should stop the tool call instead of reaching the
agent. The example below uses a synthetic string to show masking, then the repository's
hidden-clause PDF to show the blocking path. It calls the tool function directly, so it runs
offline without an agent SDK, model, or API key.

```python title="agent_tool_guard.py"
--8<-- "examples/agent_tool_guard.py"
```

Run `python docs/examples/agent_tool_guard.py` from the repository root. The
`read_document_for_agent` function is the tool boundary: register it as a tool with
PydanticAI or the OpenAI Agents SDK, and keep the `cd.load(..., block=True)` check inside
the function so every invocation is guarded.

## Finding a citation on the original page

Use `original_span` to translate a nonempty slice of cleaned text into a slice of the
original reading. Both use Python character indices, starting at zero and excluding the end.

```python title="offsets.py"
--8<-- "examples/offsets.py"
```

For a file, search each entry in `doc.pages` and pass its page number. The headings in
`doc.text` are added when the pages are joined, so they have no source offsets.

```python
for page, text in doc.pages:
    start = text.find(quote)
    if start >= 0:
        left, right = doc.original_span(start, start + len(quote), page=page)
        print(page, left, right)
```

The original is the text the reader extracted from that page, including OCR or a vision
transcription when used. These positions count characters, not PDF coordinates or file
bytes. For strings and Docling Markdown, use `doc.text` and omit `page`.

A slice that touches a replacement marker covers its entire source passage or numbered
identifier. A slice spanning a deletion includes the deleted characters between its ends.
The source slice may therefore contain sensitive or hidden content. Keep it out of prompts.

`doc.removed_spans` lists each `cd.RemovedSpan` by `page`, `start`, `end` and `kind`
(`passage` or `invisible`), without storing the removed text. An invisible run inside a
passage has its own entry. Ordinary masks preserve length. Numbered masks shift later
offsets but do not count as removals.

## Turning masking and detection off

Masking and taking out hidden text are separate, and each has its own switch:

```python
cd.load("report.pdf", mask=False)                 # identifiers stay; hidden text is taken out
cd.load("report.pdf", detect=False)               # hidden text stays; identifiers are masked
cd.load("report.pdf", mask=False, detect=False)   # the text as read, unchanged
```

With both off, `load` still chooses the reader for each page and runs OCR or your vision
model, so it works as a router that does not touch the text. The result still counts what it
found and gives its verdict, so `verdict` says `stop` for a document that held an instruction
even though the instruction was left in. Keep that text away from a model unless you mean it
to read it.

## Sending pages to a vision model

By default every page is read offline, from its text layer or with local OCR. To have the
pages that need it read by a vision model, pick a [routing tier](routing.md#tiers) and give
`load` the model, as a function of your own that is given a `cd.VisionPage` and returns the
text. complydoc holds no key and runs no model:

```python
def read(page: cd.VisionPage) -> str:
    return my_client.transcribe(page.image)   # your provider, your key

doc = cd.load("report.pdf", tier="balanced", vision=read)
```

| Tier | Pages sent to vision | ParseBench 2 | olmOCR-bench |
| --- | --- | --- | --- |
| `free` | none | 44.8 | 30.1 |
| `economy` | the routing rules' pages | 64.5 | 50.5 |
| `balanced` | about 30% of typical pages, picked by a model | 66.9 | 64.4 |
| `quality` | about 40% | 71.1 | 66.2 |
| `vision` | every page | 84.2 | 71.1 |

What the model reads is masked and searched for instructions like the rest. A model
registered with `cd.register_vision_model` is used when `vision=` is not given. `cd.Gateway`
takes the same `tier` and `vision`.

## With your own loader

`load` does not replace LangChain, LlamaIndex or Docling. Use them to read, and `load` to
clean what they return, or have `load` read and hand its pages on:

```python
docs = cd.load(PyPDFLoader("acme.pdf").load())   # LangChain documents, cleaned
nodes = cd.load("acme.pdf").llamaindex()         # one LlamaIndex Document per page
```

`.langchain()` and `.llamaindex()` put `source`, `page` and `verdict` in each document's
metadata.

## Hidden instructions

Instructions are found by patterns, and by a classifier when you register one with
`cd.register_instruction_classifier`. `load` uses whichever is registered.
