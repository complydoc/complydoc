# Load a document safely

`cd.load` is one call that gives you a document's text ready to hand to a model: identifiers
masked, and hidden text and text written as instructions to a model taken out.

```python title="load.py"
--8<-- "examples/load.py"
```

It does what [`cd.Gateway`](gateway.md) does, so a document read here and one an assistant
opens through `complydoc mcp` come out the same. Nothing reaches the network.

| Step | What happens |
| --- | --- |
| Read | Each page is read with the cheapest reader that keeps its content: the text layer, or local OCR for a scan. [Routing](routing.md) says which pages need more. |
| Mask | Names, organisations, IBANs and the other [categories](categories.md) are masked, with [Veil 1 Mini](veil-mini.md) once it is downloaded. |
| Take out | Hidden passages, invisible characters and text addressed to a model are replaced by `[hidden text removed]`. |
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
