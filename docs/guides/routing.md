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

## Tiers

`routing.tier` picks how much goes to vision in one setting, from cheapest to most thorough:

```yaml
routing:
  tier: balanced
```

Scores on two public benchmarks, on pages or files the models did not train on, with the share
of pages sent to vision:

| Tier | What decides | ParseBench 2 (Datalab Balanced as the vision reader) | olmOCR-bench (GLM-OCR) |
| --- | --- | --- | --- |
| `free` | text layer and OCR, no vision model | 44.8, 0% | 30.1, 0% |
| `economy` | the table and picture rules, the default | 64.5, 40% | 50.5, 25% |
| `balanced` | the model below, `model_vision_pct: 30` | 66.9, 33% | 64.4, 63% |
| `quality` | the model, `model_vision_pct: 40` | 71.1, 45% | 66.2, 73% |
| `vision` | every page | 84.2, 100% | 71.1, 100% |

olmOCR-bench has many scans and formulas, so the model sends more of it to vision than of a
folder of reports. A setting given beside a tier, such as `model_vision_pct`, wins over it.
To also choose which vision reader each page goes to, see `readers` below.

## Letting a model decide text or vision

The rules look for tables with merged headers and pages that are mostly picture. A page can
lose more than that to its text layer: a chart, a formula, a reading order the layer scrambles.
With `text_or_vision: model`, two small models decide instead, from the same measurements:

```yaml
routing:
  text_or_vision: model
  model_vision_pct: 30   # share of typical pages to send to vision
```

One predicts how much of the page's words the text layer carries. It learned from about 69,000
public pages whose text is known, from [DocLayNet](https://huggingface.co/datasets/docling-project/DocLayNet-v1.2)
and [olmOCR-mix](https://huggingface.co/datasets/allenai/olmOCR-mix-1025). The other predicts
the points a vision reader adds on the page, learned from ParseBench 2. A page without a usable
text layer goes to vision whatever they say.

Sending the same share of pages to vision as the rules:

| Benchmark | Rules | Model |
| --- | --- | --- |
| [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench), GLM-OCR as the vision reader, 25% of pages | 50.5 | 53.9 |
| olmOCR-bench, FireRed-OCR, 25% | 47.5 | 49.8 |
| ParseBench 2, Datalab Balanced, 40% | 64.5 | 69.6 |

Neither model trains on olmOCR-bench; on ParseBench 2, each page is scored by a gain model that
did not see its file. At the default `model_vision_pct`, the model sent 33% of ParseBench 2's
pages to vision and scored 66.9, and 63% of olmOCR-bench's, which has many scans and formulas,
and scored 64.4 with GLM-OCR. The models know only what complydoc measures, so most of what a
perfect choice would gain is still out of reach: 64.6 on olmOCR-bench at 25%.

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
and the outputs its leaderboard publishes for each reader. Choosing among many paid readers has not
paid for itself there. Measured again on 29 December 2026, on documents it did not train on, the
model over all nine readers scored 89.1 at 0.73 cents a page. LlamaParse Cost Effective on every
page scored 88.9 at 0.30 cents, and LlamaParse Agentic 90.8 at 1.00 cent. If one low-cost reader
suits your documents, send it every page that needs vision.

In the first run, between the text layer and Datalab Balanced alone, at the share of pages the
rules send, it scored 71.6 where the rules score 64.5. These are in-distribution numbers, and the
benchmark weights chart pages heavily. On olmOCR-bench, documents it was not trained on, it chose
no better than the rules;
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
