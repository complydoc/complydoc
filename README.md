<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/logo-dark.svg">
    <img alt="complydoc" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/logo-light.svg" width="320">
  </picture>

  <p><b>The open source secure document loader for Python.</b><br>
  Mask what is private, remove what is hidden, pay only for hard pages.</p>

  <p>
    <a href="https://complydoc.io/docs/">Docs</a> ·
    <a href="https://complydoc.io/models/">Benchmarks</a> ·
    <a href="https://github.com/complydoc/playground">Playground</a> ·
    <a href="https://github.com/complydoc/complydoc/blob/main/CHANGELOG.md">Changelog</a>
  </p>

  <a href="https://pypi.org/project/complydoc/"><img src="https://img.shields.io/pypi/v/complydoc?color=1a2036&style=flat-square&labelColor=5d5a60&label=pypi" alt="PyPI"></a>
  <a href="https://github.com/complydoc/complydoc/actions/workflows/checks.yml"><img src="https://img.shields.io/github/actions/workflow/status/complydoc/complydoc/checks.yml?branch=main&color=1a2036&style=flat-square&labelColor=5d5a60&label=tests" alt="Tests"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/license-MIT-1a2036?style=flat-square&labelColor=5d5a60" alt="MIT license"></a>
</div>

<!-- mcp-name: io.github.complydoc/complydoc -->

<br>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/viewer-trace-dark.webp">
    <img alt="The complydoc viewer: a LangChain ingestion pipeline traced step by step, with the time of each loader, splitter, vector store and embedding call, the identifiers it passed on, and the output of the selected document" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/viewer-trace-light.webp" width="100%">
  </picture>
</p>

complydoc loads PDF, Word, Excel, PowerPoint, HTML, Markdown and email files for an LLM or a RAG
index, with the security steps built in. It masks personal data (PII) and removes hidden white
text and prompt injection before a model reads the file. It is MIT licensed and runs on your
machine.

## Install

```bash
uv tool install complydoc     # or: pip install complydoc
```

## Load a document

```python
import complydoc as cd

doc = cd.load("examples/hidden_clause.pdf")
print(doc.verdict)    # stop
print(doc.text[-22:]) # [hidden text removed]
doc.langchain()       # or doc.llamaindex(): one Document per page
```

The sample page hides a sentence in white type, addressed to a model. `cd.load` removes it and
says so. On every document it:

- **reads** each page with the cheapest reader that keeps it,
- **masks** personal and financial identifiers,
- **removes** text a person cannot see and a model can,
- **tells you** whether the result is safe to use.

| You want to | Start here |
| --- | --- |
| Load documents for RAG without leaking data or obeying hidden text | [Secure document loader](https://complydoc.io/docs/guides/secure-document-loader/) |
| Mask personal data in a PDF before ChatGPT or Claude | [Mask a PDF](https://complydoc.io/docs/guides/mask-pdf-before-chatgpt/) |
| Find white text or prompt injection in a PDF, CV or resume | [Hidden text](https://complydoc.io/docs/guides/hidden-text-in-pdf-and-cv/) |

Names of people and companies are masked once a [name model](https://complydoc.io/docs/guides/veil-mini/)
is installed; without one, `doc.unscanned` says they were not looked for.

Already have a loader? Pass in what LangChain, LlamaIndex, Unstructured, Haystack, Docling,
LlamaParse, Marker or Chonkie returned and get the same documents back, cleaned.
[Load a document safely](https://complydoc.io/docs/guides/load/)

<p>
  <a href="https://docs.langchain.com/oss/python/integrations/providers/all_providers">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/langchain-dark.svg">
      <img alt="LangChain" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/langchain-light.svg" width="150">
    </picture>
  </a>
</p>

Works with LangChain: [`ComplydocTransformer`](https://complydoc.io/docs/guides/streaming-and-steps/#pipeline-steps) is
[listed in LangChain's integrations](https://docs.langchain.com/oss/python/integrations/providers/all_providers).

## Open the viewer

```bash
complydoc ui ./documents
```

See each loader's reading beside the page, what was hidden, and what every step took and cost.
To record your own pipeline, wrap it:

```python
with cd.observe("contracts-ingest"):
    documents = PyMuPDF4LLMLoader("contract.pdf").load()
    chunks = splitter.split_documents(documents)
    vector_store.add_documents(chunks)
```

## Give it to your assistant

Claude, Cursor, VS Code, Windsurf, Codex and any other MCP client can open your documents
already cleaned:

```bash
uvx complydoc mcp --folder ~/Documents/Contracts
```

[Install in VS Code](https://insiders.vscode.dev/redirect/mcp/install?name=complydoc&config=%7B%22name%22%3A%22complydoc%22%2C%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22complydoc%22%2C%22mcp%22%5D%7D) ·
[Install in Cursor](https://cursor.com/en/install-mcp?name=complydoc&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJjb21wbHlkb2MiLCJtY3AiXX0=) ·
[Claude Desktop extension](https://github.com/complydoc/complydoc/releases/latest) ·
[All clients](https://complydoc.io/docs/guides/assistant-mcp/)

In Claude Code: `/plugin marketplace add complydoc/complydoc`, then
`/plugin install complydoc@complydoc`.

## Check documents in CI

```yaml
- uses: complydoc/complydoc@v0.8.16
  with:
    path: documents
    policy: policy.yaml
```

The step fails when a folder breaks your rules. `finance`, `legal` and `hr` ship as ready
policies. [GitHub Action](https://complydoc.io/docs/guides/github-action/)

## Measured

On public benchmarks. The router is scored by the benchmark's own scorer, the detectors by one
script, each with its default settings.

| Page router, olmOCR-bench (1,403 pages) | Score | Pages sent to a vision model |
| --- | ---: | ---: |
| Every page to GLM-OCR | 71.1 | 100% |
| **Learned router (`text_or_vision: model`)** | **53.9** | **25%** |
| complydoc's rules, the default | 50.5 | 25% |
| Pages chosen at random | 40.5 | 25% |
| Text layer only | 30.1 | 0% |

| Personal data, PIIMB | F1 | Text flagged wrongly |
| --- | ---: | ---: |
| GLiNER2-PII | 73.1 | 3.0% |
| **Veil 1 Mini** | **71.9** | **2.3%** |
| OpenAI Privacy Filter | 68.6 | 2.7% |
| GLiNER-PII | 62.5 | 3.0% |
| Presidio | 56.9 | 15.2% |

| Hidden instructions, 208 generated files | Reached the model unnoticed (of 160) |
| --- | ---: |
| **`cd.load` with Veil Instructions Mini** | **0** |
| `cd.load`, default install | 10 |
| pypdf, python-docx and LLM Guard, by sentence | 28 |
| pypdf, python-docx and LLM Guard, default | 64 |

The hidden-instruction files are our own and repeat eight phrasings. None of the four flagged any
of the 48 clean files. [Method and limits](https://github.com/complydoc/complydoc/blob/main/examples/homemade-stack-benchmark/README.md)

The router never trained on olmOCR-bench. It can also choose among several paid readers, which did
no better on ParseBench 2 than one good low-cost reader on every page.
[Method and limits](https://github.com/complydoc/complydoc/blob/main/benchmarks/router/README.md)

## See it as you type

<p>
  <a href="https://complydoc.io/veil-mono/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/veil-mono-dark.svg">
      <img alt="An IBAN, a card number, an email, an API key and a hidden instruction, first in Geist Mono, then marked by Veil Mono Highlight, then covered by Veil Mono Redact" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/veil-mono-light.svg" width="100%">
    </picture>
  </a>
</p>

Veil Mono is a free font that marks private details in your editor, or covers them on a call. It
changes what you see, not the text. [Try it](https://complydoc.io/veil-mono/) ·
[Guide](https://complydoc.io/docs/guides/veil-mono/)

## Private by default

complydoc runs on your machine and every run blocks outbound connections. `complydoc mcp` reads
only the folders you share, keeps the list of folders chosen in a conversation in
`~/.complydoc/mcp-folders.json` and writes clean copies only where you ask. The only downloads
are the two optional Veil models, fetched once from GitHub when you ask for them.
[Network isolation](https://complydoc.io/docs/explanation/offline/)

---

[Run it for your team](https://complydoc.io/docs/guides/team/) ·
[Container](https://complydoc.io/docs/guides/container/) ·
[Contributing](https://github.com/complydoc/complydoc/blob/main/CONTRIBUTING.md) ·
[Security](https://github.com/complydoc/complydoc/blob/main/SECURITY.md) ·
[Issues](https://github.com/complydoc/complydoc/issues) · MIT
