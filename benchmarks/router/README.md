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
  per page. Over all nine readers it matches LlamaParse Agentic on every page for 70% of the
  price.
- The model is trained and scored on the same benchmark, on different files. The documents are
  of the same kinds, so this is in-distribution. olmOCR-bench is the check on documents it has
  not seen.
- ParseBench 2 weights chart pages heavily and the text layer scores nothing on them, so on this
  benchmark much of the gain is sending charts to a vision reader. A folder without charts gains
  less.
- A perfect choice per page would score 95.1 at 0.41 cents. The model is far from it; better page
  signals, not more readers, are where the next points are.
