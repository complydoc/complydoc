<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/logo-dark.svg">
    <img alt="complydoc" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/logo-light.svg" width="320">
  </picture>

  <p><b>See what your AI reads. Mask what is private, remove what is hidden, pay only for hard pages.</b></p>

  <p>
    <a href="https://complydoc.io/docs/">Docs</a> ·
    <a href="https://complydoc.io/models/">Benchmarks</a> ·
    <a href="https://github.com/complydoc/playground">Playground</a> ·
    <a href="https://github.com/complydoc/complydoc/blob/main/CHANGELOG.md">Changelog</a>
  </p>

  <a href="https://pypi.org/project/complydoc/"><img src="https://img.shields.io/pypi/v/complydoc?color=1a2036&labelColor=5d5a60&label=pypi" alt="PyPI"></a>
  <a href="https://github.com/complydoc/complydoc/actions/workflows/checks.yml"><img src="https://img.shields.io/github/actions/workflow/status/complydoc/complydoc/checks.yml?branch=main&color=1a2036&labelColor=5d5a60&label=tests" alt="Tests"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/license-MIT-1a2036?labelColor=5d5a60" alt="MIT license"></a>
</div>

<!-- mcp-name: io.github.complydoc/complydoc -->

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/viewer-trace-dark.webp">
  <img alt="The complydoc viewer: a LangChain ingestion pipeline traced step by step, with the time of each loader, splitter, vector store and embedding call, the identifiers it passed on, and the output of the selected document" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/viewer-trace-light.webp" width="100%">
</picture>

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

Already have a loader? Pass in what LangChain, LlamaIndex, Unstructured, Haystack, Docling,
LlamaParse, Marker or Chonkie returned and get the same documents back, cleaned.
[Load a document safely](https://complydoc.io/docs/guides/load/)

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
- uses: complydoc/complydoc@v0.8.11
  with:
    path: documents
    policy: policy.yaml
```

The step fails when a folder breaks your rules. `finance`, `legal` and `hr` ship as ready
policies. [GitHub Action](https://complydoc.io/docs/guides/github-action/)

## Measured

On public benchmarks. The router is scored by the benchmark's own scorer, the detectors by one
script, each with its default settings.

| Page router, ParseBench 2 (4,296 pages) | Score | Cents per page |
| --- | ---: | ---: |
| **complydoc router over nine readers** | **88.5** | **0.87** |
| LlamaParse Agentic, every page | 88.5 | 1.25 |
| Parse Gateway (LlamaIndex) | 88.3 | 1.99 |
| Text layer only | 44.8 | 0 |

| Personal data, PIIMB | F1 | Text flagged wrongly |
| --- | ---: | ---: |
| GLiNER2-PII | 73.1 | 3.0% |
| **Veil 1 Mini** | **71.9** | **2.3%** |
| OpenAI Privacy Filter | 68.6 | 2.7% |
| GLiNER-PII | 62.5 | 3.0% |
| Presidio | 56.9 | 15.2% |

The router is trained and scored on ParseBench 2, on different files but similar documents. The
benchmark weights charts heavily, so a folder without charts gains less.
[Method and limits](https://github.com/complydoc/complydoc/blob/main/benchmarks/router/README.md)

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
