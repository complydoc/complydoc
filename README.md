<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/logo-dark.svg">
    <img alt="complydoc" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/logo-light.svg" width="42%">
  </picture>

  <h3>Get document loading right.</h3>
  <p>Load documents safely, cheaply and observably: masked identifiers, hidden instructions removed, the cheapest reader per page.</p>

  <a href="https://pypi.org/project/complydoc/"><img src="https://img.shields.io/pypi/v/complydoc?color=56b4e0&label=pypi" alt="PyPI"></a>
  <a href="https://github.com/complydoc/complydoc/actions/workflows/checks.yml"><img src="https://github.com/complydoc/complydoc/actions/workflows/checks.yml/badge.svg?branch=main" alt="Tests"></a>
  <a href="https://complydoc.io/docs/"><img src="https://img.shields.io/badge/docs-complydoc-56b4e0" alt="Documentation"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/license-MIT-56b4e0" alt="License"></a>
  <a href="https://glama.ai/mcp/servers/complydoc/complydoc"><img src="https://glama.ai/mcp/servers/complydoc/complydoc/badges/score.svg" alt="complydoc/complydoc MCP server"></a>
</div>

<!-- mcp-name: io.github.complydoc/complydoc -->

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/viewer-trace-dark.webp">
  <img alt="The complydoc viewer: a LangChain ingestion pipeline traced step by step, each loader, splitter, vector store and embedding call on a time axis with its time, cost and the identifiers it passed on" src="https://raw.githubusercontent.com/complydoc/complydoc/main/.github/images/viewer-trace-light.webp" width="100%">
</picture>

`cd.load()` is the load step for AI: it reads each page of a document with the cheapest
reader that keeps it, masks personal and financial identifiers, takes out text a reader
cannot see but a model can, and tells you whether the result is safe to use. It runs on your
machine and nothing leaves it.

```bash
uv tool install complydoc     # or: pip install complydoc
```

```python
import complydoc as cd

doc = cd.load("examples/hidden_clause.pdf")
print(doc.verdict)    # stop
print(doc.text[-22:]) # [hidden text removed]
doc.langchain()       # or doc.llamaindex(): one Document per page
```

The sample page hides a sentence in white type, addressed to a model. `cd.load` removes it and
says so. It works beside LangChain, LlamaIndex, Unstructured, Haystack, Docling, LlamaParse,
Marker and Chonkie: give it what their loaders returned and you get the same documents back,
cleaned. See [Load a document safely](https://complydoc.io/docs/guides/load/).

`complydoc ui ./documents` opens the viewer on a folder: each loader's reading side by side,
what was hidden, every ingestion step with its time and cost.

## Architecture

![Complydoc  /  From input to decision. Three ways to use the Python package. Paths in the first two columns start at src/complydoc/.](.github/images/complydoc-architecture.svg)

## Measured

Public benchmarks only. The router is scored by the benchmark's own scorer, with the harness in
[`benchmarks/router`](benchmarks/router/README.md). The personal data detectors are run and
scored by one script, per character, each with its default settings.

| Page router, ParseBench 2 (4,296 pages) | Score | Cents per page |
| --- | --- | --- |
| Text layer only | 44.8 | 0 |
| Parse Gateway (LlamaIndex) | 88.3 | 1.99 |
| LlamaParse Agentic, every page | 88.5 | 1.25 |
| **complydoc router over nine readers** | **88.5** | **0.87** |

| Personal data, PIIMB | F1 | Text flagged wrongly |
| --- | --- | --- |
| GLiNER2-PII | 73.1 | 3.0% |
| **Veil 1 Mini** | **71.9** | **2.3%** |
| OpenAI Privacy Filter | 68.6 | 2.7% |
| GLiNER-PII | 62.5 | 3.0% |
| Presidio | 56.9 | 15.2% |

Limits: the router is trained and scored on ParseBench 2, on different files but similar
documents. ParseBench 2 weights charts heavily, so a folder without charts gains less. Details are in the
[router study](benchmarks/router/README.md) and the
[benchmarks page](https://complydoc.io/benchmarks/).

## In your assistant

`complydoc mcp` lets any MCP client, such as Claude, Cursor, VS Code (Copilot),
Windsurf or Codex, open documents with personal and financial details masked and hidden
instructions taken out. It runs on your machine:

```bash
uvx complydoc mcp --folder ~/Documents/Contracts
```

[![Install in VS Code](https://img.shields.io/badge/VS_Code-Install_complydoc-0098FF?logo=visualstudiocode&logoColor=white)](https://insiders.vscode.dev/redirect/mcp/install?name=complydoc&config=%7B%22name%22%3A%22complydoc%22%2C%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22complydoc%22%2C%22mcp%22%5D%7D)
[![Install in Cursor](https://img.shields.io/badge/Cursor-Install_complydoc-000000?logo=cursor&logoColor=white)](https://cursor.com/en/install-mcp?name=complydoc&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJjb21wbHlkb2MiLCJtY3AiXX0=)

It is in the [MCP Registry](https://registry.modelcontextprotocol.io) as
`io.github.complydoc/complydoc`, as a Claude Desktop extension on the
[releases page](https://github.com/complydoc/complydoc/releases/latest), as a Claude Code
plugin (`/plugin marketplace add complydoc/complydoc`, then `/plugin install complydoc@complydoc`) and as the image
`ghcr.io/complydoc/complydoc`. The setup for each client is in
[Documents into an assistant, cleaned](https://complydoc.io/docs/guides/assistant-mcp/).

## Observe a pipeline

```python
import complydoc as cd

with cd.observe("contracts-ingest"):
    documents = PyMuPDF4LLMLoader("contract.pdf").load()
    chunks = splitter.split_documents(documents)
    vector_store.add_documents(chunks)
```

Every loader, splitter, embedding call and vector store becomes a step, with its settings,
time, tokens, cost and the identifiers it passed on. Open it with `complydoc ui`.

## What it shows

- **Traces** of each ingestion step, and how runs compare over time.
- **Loader diffs**: each loader's reading of a page side by side, with the page itself.
- **Identifiers** from Europe, the Americas, India and Australia, checksum-validated and
  masked until you choose to see them.
- **Hidden content**: text a reader does not see and a model does, and instructions
  written to a model.
- **Evals**: the facts a document must keep, checked on every reading.
- **Chunks and cost**: splitters side by side, and tokens priced across models.

## In CI

```yaml
- uses: complydoc/complydoc@v0.8.11
  with:
    path: documents
    policy: policy.yaml
```

`complydoc check` fails when a folder breaks your rules; `finance`, `legal` and `hr` ship as
ready policies. See [GitHub Action](https://complydoc.io/docs/guides/github-action/).

## Privacy

complydoc runs on your machine and sends nothing anywhere: every run blocks outbound
connections. `complydoc mcp` reads only the folders you share, keeps the list of folders
chosen in a conversation in `~/.complydoc/mcp-folders.json` and writes clean copies only
where you ask. The only downloads are the two optional Veil models, for names and for hidden
instructions, each fetched once from GitHub when you ask for it. Questions go to the
[issue tracker](https://github.com/complydoc/complydoc/issues).

## More

- [Documentation](https://complydoc.io/docs/), and the
  [playground](https://github.com/complydoc/playground) with everything ready to run
- [Run it for your team](https://complydoc.io/docs/guides/team/), in a
  [container](https://complydoc.io/docs/guides/container/) or from a bucket
- [Network isolation](https://complydoc.io/docs/explanation/offline/): every
  run blocks outbound connections and records that it did
- Optional extras for scans and names: `complydoc doctor` says what is installed and how to
  add the rest
- [Changelog](https://github.com/complydoc/complydoc/blob/main/CHANGELOG.md) ·
  [Contributing](https://github.com/complydoc/complydoc/blob/main/CONTRIBUTING.md) ·
  [Security](https://github.com/complydoc/complydoc/blob/main/SECURITY.md) · MIT

If complydoc is useful to you, a star helps other engineers find it.
