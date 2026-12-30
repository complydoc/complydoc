# Router study

How complydoc's page router is measured and trained, on public benchmarks only. Everything here
can be run again from scratch without calling a parsing service.

## Data

- [ParseBench 2](https://huggingface.co/datasets/llamaindex/ParseBench-2) (LlamaIndex, Apache
  2.0): about 2,000 pages of public enterprise documents in 13 subsets (text, formatting,
  tables, charts, layout, forms), scored on six dimensions by the
  [official scorer](https://github.com/run-llama/ParseBench). Its overall score is the mean of
  the six, 0 to 100.
- [ParseBench-2-results](https://huggingface.co/datasets/llamaindex/ParseBench-2-results): the
  output every leaderboard reader returned for every page. The study scores those outputs
  again with the official scorer instead of calling the readers, so a router's run is the
  same pages, the same outputs and the same scorer as the leaderboard.
- The text layer is [LiteParse](https://github.com/run-llama/liteparse) without OCR, run
  locally. It is the free tier of LlamaIndex's own router.
- [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench) (Ai2, ODC-BY), 1,403
  pages with unit tests, as a second benchmark the model never trains on.

Prices are the leaderboard's, in US cents per page.

## Steps

```bash
git clone https://github.com/run-llama/ParseBench ../ParseBench
(cd ../ParseBench && uv sync --extra liteparse --extra local --extra llamaparse --extra reducto)
uv pip install lightgbm scikit-learn huggingface_hub

python benchmarks/router/fetch.py --parsebench ../ParseBench          # data, outputs, scores
python benchmarks/router/pages.py ../ParseBench/data_parsebench-2 work/pb2
../ParseBench/.venv/bin/python benchmarks/router/gateway.py ../ParseBench/data_parsebench-2 work/pb2.gateway.jsonl
python benchmarks/router/public_pages.py --out work/public       # 69,000 public pages, labelled
cd benchmarks/router
python study.py --parsebench ../../../ParseBench --work ../../work      # results.json
python train.py --parsebench ../../../ParseBench --work ../../work      # the shipped model
```

`fetch.py` takes about an hour on four cores, most of it the official scorer. Set
`HF_HUB_DISABLE_XET=1` if downloads stall.

`gateway.py` reproduces LlamaIndex's
[Parse Gateway](https://github.com/run-llama/parse-gateway) from its published code: LiteParse's
complexity signals, then `classifyPageTier` with layout included, sending each page to LiteParse
or to one of LlamaParse's three tiers.

## How a router is scored

Every reader has a score for every page from the official scorer. A router picks a reader per
page; its run is the pages' scores added up the way the overall score adds them. Learned routers
are scored with five-fold cross-validation, split by file, so no page is scored by a model that
saw it.

## Results

### Measured again on 29 December 2026

Choosing among nine paid readers does not pay for itself on ParseBench 2. We scored the published
outputs of every reader again with the current official scorer and the prices of that day, and
split the pages by source document as well as by file.

| Reader or router | Score | Cents per page |
| --- | --- | --- |
| LlamaParse Cost Effective on every page | 88.9 | 0.30 |
| The model over all nine readers, 3 points per cent | 89.1 | 0.73 |
| LlamaParse Agentic on every page | 90.8 | 1.00 |
| LlamaParse Agentic Plus on every page | 93.2 | 2.50 |

- The model's 0.2 points over Cost Effective could be chance (95% interval -0.5 to 0.9), and it
  costs more than twice as much.
- It no longer matches LlamaParse Agentic. Agentic scores higher than before and costs less.
- With the split by file used below, 48% of the test pages came from a document that also had
  pages in training. Splitting by document takes about 0.6 points off the model.
- The scorer has changed for forms, so scores are up to half a point higher than the leaderboard's.

If one low-cost reader suits your documents, use it for every page that needs vision, and let the
rules or `text_or_vision: model` decide which pages those are.

### First run

These are the numbers of the first run, with the scorer and prices of that time. The results above
replace what they say about nine readers.

ParseBench 2, 4,296 pages, overall score out of 100 and US cents per page. Learned routers are
scored on held-out folds.

| Reader or router | Score | Cents per page |
| --- | --- | --- |
| Text layer only | 44.8 | 0 |
| complydoc's rules, text or Datalab Balanced (40% of pages to Datalab) | 64.5 | 0.16 |
| The model, text or Datalab Balanced, same 40% | 71.6 | 0.16 |
| Datalab Balanced on every page | 84.2 | 0.40 |
| LlamaParse Agentic on every page | 88.5 | 1.25 |
| Parse Gateway (LiteParse and LlamaParse tiers) | 88.3 | 1.99 |
| The model over the same four readers, 3 points per cent | 90.1 | 1.26 |
| The model over all nine readers, 3 points per cent | 88.5 | 0.87 |
| The model over all nine readers, 8 points per cent | 86.8 | 0.51 |
| LlamaParse Agentic Plus on every page | 91.7 | 2.81 |

Choosing between the text layer and one vision reader, at the same share of pages sent:

| Pages to Datalab | Rules | Model, measurements only | Model with the picture | Best possible |
| --- | --- | --- | --- | --- |
| 30% | | 67.0 | 68.0 | 74.7 |
| 40% | 64.5 | 70.5 | 71.6 | 78.6 |
| 50% | | 73.6 | 74.6 | 81.2 |
| 70% | | 78.8 | 79.4 | 84.4 |

What the numbers mean:

- Over LlamaParse's own readers, the model scores 1.8 points more than Parse Gateway for 37% less
  per page. Over all nine readers it matched LlamaParse Agentic on every page for 70% of the
  price, which the later run above does not confirm.
- The model is trained and scored on the same benchmark, on different files. The documents are
  of the same kinds, so this is in-distribution. olmOCR-bench is the check on documents it has
  not seen.
- ParseBench 2 weights chart pages heavily and the text layer scores nothing on them, so on this
  benchmark much of the gain is sending charts to a vision reader. A folder without charts gains
  less.
- A perfect choice per page would score 95.1 at 0.41 cents. The model is far from it; better page
  signals, not more readers, are where the next points are.

### On documents the model has not seen

[olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench), 1,403 pages (arXiv math,
old scans, multi-column, tables, tiny text), scored by its own unit tests. None of its readers is
one the model knows, so the check is narrower: choosing between the text layer and one open vision
model whose outputs are published in
[staghado/olmocr-bench-results](https://huggingface.co/datasets/staghado/olmocr-bench-results),
sending the same share of pages as the rules.

| Vision reader | Text only | Every page | Rules (25% sent) | Model, same 25% | Random 25% | Best possible |
| --- | --- | --- | --- | --- | --- | --- |
| GLM-OCR | 30.1 | 71.1 | 50.5 | 50.6 | 40.5 | 64.6 |
| FireRed-OCR 2B | 30.1 | 60.6 | 47.5 | 46.0 | 37.4 | 61.0 |

Here the model is no better than the rules. What it learned on ParseBench 2 is, to a large extent,
ParseBench 2: the 7-point gain there does not carry over to these documents. Training on many more
public pages, with ParseBench 2 and olmOCR-bench kept for testing only, is what the next section
does.

### Text or vision, trained on public pages

`public_pages.py` labels about 69,000 public pages, from DocLayNet and olmOCR-mix, with how much
of each page's known text its text layer carries. A model over complydoc's measurements learns
that, and a second learns from ParseBench 2 what a vision reader adds; complydoc adds their ranks
(`routing.text_or_vision: model`). `olmocr.py check` and `study.py` score it.

At the rules' share of pages sent to vision:

| Benchmark | Rules | Model | Random | Best possible |
| --- | --- | --- | --- | --- |
| olmOCR-bench, GLM-OCR, 25% | 50.5 | 53.9 | 40.5 | 64.6 |
| olmOCR-bench, FireRed-OCR, 25% | 47.5 | 49.8 | 37.4 | 61.0 |
| ParseBench 2, Datalab Balanced, 40% | 64.5 | 69.6 | 60.6 | 78.6 |

With `model_vision_pct` (the share of the public pages that would go to vision):

| `model_vision_pct` | ParseBench 2 | olmOCR-bench, GLM-OCR |
| --- | --- | --- |
| 20 | 60.9, 21% sent | 60.7, 44% sent |
| 30 | 66.9, 33% sent | 64.4, 63% sent |
| 40 | 71.1, 45% sent | 66.2, 73% sent |

What did not help, tried on the same split: a small CNN fine-tuned on the 69,000 thumbnails
(under a point on ParseBench 2, nothing on olmOCR-bench); comparing the text layer's boxes with
the ink on the page and the shape of its words (better at predicting text quality, no better at
routing); counting tables and formulas in the known text as structure the layer loses. The rest
of the gap needs to know what a vision reader gets right on pages like these, which the public
labels do not say.
