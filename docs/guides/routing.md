# Page routing

Sending every page to a vision model reads anything and costs the most. Reading
the text layer costs the least and returns nothing for a scan. Most folders are a
mix, and `complydoc routing` works out which pages need what:

```bash
complydoc routing ~/contracts --no-ocr
```

```
Route   Pages  Documents
text        7          7
ocr         0          0
vision      3          3

Every page                              Cost
by the route it needs                $0.0115
from its text layer                  $0.0022
text layer, scans through local OCR  $0.0022
as an image to a vision model        $0.0320
```

It writes `complydoc-routing.json`, a manifest an ingestion job can read, and
`complydoc-routing-report.json`, the run as a report, which `complydoc ui` opens.

## How each page is decided

With a vision model available, which is the default:

| Route | When |
| --- | --- |
| `text` | A usable text layer, and nothing on the page that plain text loses |
| `vision` | No usable text layer, or plain text would lose the page |

A page with a text layer takes the vision route when the layer is not text (a
font that does not map to characters, or an embedded OCR layer that read noise;
pages of figures and text in any script count as text),
when it carries a table with merged or stacked header cells, or when it is mostly
picture with a caption for a text layer. A page with no text layer always takes
it. Every page carries the reason for its route, so a plan can be argued with.

Without a vision model, set `vision: false` and routing uses only what costs
nothing:

| Route | When |
| --- | --- |
| `text` | A text layer, whatever its state |
| `ocr` | No usable text layer |

Where OCR will read a page poorly, a coarse scan or one it read with low
confidence, the plan says a vision model would read it better.

These rules are the ones that kept the most on two public parsing benchmarks,
measured page by page against the cheapest reader that loses nothing. Two findings
shaped them. On pages with no text layer, local OCR kept far less than a vision
model. And a poor text layer still kept more than OCR, which is why the free plan
reads it.

The thresholds are in `readiness.yaml` under `routing`:

```yaml
routing:
  vision: true
  min_characters: 40
  min_text_coverage_pct: 30
  picture_share_pct: 50
  max_caption_chars: 500
  max_control_char_pct: 2
  min_wordlike_pct: 50
  vision_for_tables: complex
```

`vision_for_tables` decides which pages go to a vision model for their tables:

| Value | Pages sent |
| --- | --- |
| `complex` | A ruled table with merged or stacked header cells |
| `broken` | A ruled table whose rows do not survive in the text layer |
| `all` | Every ruled table, for when the table's structure matters: plain text cannot carry it |
| `none` | None; tables are read as text |

The more table pages go to a vision model, the more of the tables is kept. `complex` and
`broken` send a similar number of pages and could not be told apart on held-out benchmark
pages. On a sample of PDFs from the open web, each sends about one text-layer page in seven
and `all` about one in three.

Whether the default repays its cost depends on your documents. On held-out enterprise
documents, routing without it kept 2.5 points less while sending 8 points fewer pages to a
vision model. On 150 questions about plainly laid out company filings, it sent 42% of the
pages to a vision model and answered no more than the text layer: for a corpus like that,
`none` saves the spend. Choose `all` when what comes next needs rows and columns.

## Choosing a reader per page

With `readers` set, complydoc also picks which reader each vision page goes to. A small model
predicts, from what complydoc measures on the page and a 224-pixel picture of it, the score each
reader would get on the page, then takes the reader with the best score less its price:

```yaml
routing:
  readers: [text, datalab-balanced, llamaparse-cost-effective, llamaparse-agentic]
  points_per_cent: 3   # score points given up to save one cent a page
```

The chosen reader and why are in the manifest:

```json
{ "page": 4, "route": "vision", "reader": "llamaparse-agentic",
  "reason": "llamaparse-agentic is expected to score 91 on this page at 1.25¢, datalab-balanced 78 at 0.4¢" }
```

A page the rules send to vision never goes back to the text layer. `reader_prices` replaces the
listed prices with yours. The readers the model knows are `text`, `gpt-6-luna`, `muse-ember`,
`reducto-r1-mini`, `datalab-balanced`, `gemini-3-flash`, `llamaparse-cost-effective`,
`llamaparse-agentic` and `llamaparse-agentic-plus`.

The model was trained on [ParseBench 2](https://huggingface.co/datasets/llamaindex/ParseBench-2)
and the outputs its leaderboard publishes for each reader. On files it did not train on, choosing
among all nine readers at 3 points per cent scored 88.5 at 0.87 cents a page, what LlamaParse
Agentic scores on every page at 1.25 cents. Between the text layer and Datalab Balanced alone, at
the share of pages the rules send, it scored 71.6 where the rules score 64.5. These are
in-distribution numbers, and the benchmark weights chart pages heavily. On olmOCR-bench,
documents it was not trained on, it chose no better than the rules;
[benchmarks/router](https://github.com/complydoc/complydoc/tree/development/benchmarks/router)
has every number and the steps to reproduce them.

## The manifest

```json
{
  "model": "Claude Sonnet 5",
  "resolution": "medium",
  "counts": { "pages": { "text": 7, "ocr": 0, "vision": 3 } },
  "cost_usd": { "routed": 0.0115, "text_layer": 0.0022, "text_ocr": 0.0022, "vision": 0.0320 },
  "documents": [
    {
      "document": "vendor-assessment.pdf",
      "route": "vision",
      "pages": [
        { "page": 1, "route": "text", "reason": "a text layer covering 41% of the page", "characters": 1875 },
        { "page": 2, "route": "vision", "reason": "a table with merged or stacked header cells, which plain text loses", "characters": 640 }
      ]
    }
  ]
}
```

`--print-json` writes the same manifest to stdout and nothing else.

## From Python

```python
import complydoc as cd

report = cd.full_audit("./documents")
for document in report.documents:
    for page in document.routing.pages:
        print(document.relative_path, page.number, page.route, page.reason)

print(report.routing.routed_usd, report.routing.vision_usd)
```

`cd.full_audit` and `complydoc audit` compute routes too; the routing command
exists to write the manifest and to price the mix on its own.

## What the prices mean

The four figures use the model the report quotes and the folder's own pages.
Pages routed to the text layer or to OCR are priced on the document's text
tokens, shared between its pages by how many characters each holds, because a
run does not count the tokens of a page separately. Pages routed to vision are
priced as rendered images at the report's resolution.

A document that opens with no pages, such as an encrypted PDF, takes no route,
and the summary counts those separately rather than leaving them out.
