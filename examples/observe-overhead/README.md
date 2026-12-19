# What `cd.observe` adds to a pipeline

Runs the same LangChain ingestion pipeline without `cd.observe` and with it at each `scan`
setting, and compares the time, the memory and the size of the trace. Nothing is downloaded
and no model service is called.

```bash
uv run --group integrations python examples/observe-overhead/run.py --documents 250 1000 --repeats 3
```

`--json` prints JSON in place of the tables. The run below took about 50 minutes.

The pipeline loads N generated text files of about 2,000 characters with one loader each,
splits them into three chunks each, embeds the chunks with a fake model and adds them to an
in-memory store. A loader for each file gives a trace with more than N steps. Each run is a
process of its own, the settings take turns, and the tables show medians.

## Results

complydoc 0.8.9 (`748b01a`), langchain-core 1.6.3, Python 3.12.12, Windows 11, Intel Core
i9-14900HX, 32 GB of memory, 19 December 2026. Names were found with spaCy's
`en_core_web_sm`; Veil 1 Mini was not installed. Three runs of each.

250 documents, 750 chunks

| Run | Total | In the pipeline | Writing the report | Added per document | Peak memory | Trace on disk | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| without `observe` | 0.12 s | 0.12 s | 0.00 s | 0.00 ms | 147 MB | 0.0 MB | 0 |
| `scan="off", extracted_text=False` | 11.24 s | 0.31 s | 10.94 s | 44.49 ms | 371 MB | 5.2 MB | 253 |
| `scan="off"` | 29.33 s | 0.29 s | 29.04 s | 116.83 ms | 416 MB | 6.0 MB | 253 |
| `scan="patterns"` (default) | 65.23 s | 0.29 s | 64.94 s | 260.42 ms | 419 MB | 6.6 MB | 253 |
| `scan="full"` | 78.95 s | 0.28 s | 78.66 s | 315.29 ms | 421 MB | 6.6 MB | 253 |

1,000 documents, 3,000 chunks

| Run | Total | In the pipeline | Writing the report | Added per document | Peak memory | Trace on disk | Steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| without `observe` | 1.28 s | 1.28 s | 0.00 s | 0.00 ms | 177 MB | 0.0 MB | 0 |
| `scan="off", extracted_text=False` | 29.99 s | 0.66 s | 29.33 s | 28.71 ms | 553 MB | 20.8 MB | 1,003 |
| `scan="off"` | 62.98 s | 0.44 s | 62.54 s | 61.70 ms | 607 MB | 23.7 MB | 1,003 |
| `scan="patterns"` (default) | 262.82 s | 0.51 s | 261.25 s | 261.54 ms | 629 MB | 26.0 MB | 1,003 |
| `scan="full"` | 439.74 s | 1.38 s | 438.36 s | 438.47 ms | 629 MB | 26.0 MB | 1,003 |

"In the pipeline" is the time inside the block, and "Writing the report" the time the block
takes to close. "Added per document" is the total less the total without `observe`.

- Almost all of the cost is in closing the block. Inside it, observed runs were about 0.2 s
  slower at 250 documents; at 1,000 the run without `observe` was not the fastest, so the
  difference there is within the noise.
- With the default setting the cost is about 0.26 s a document at both sizes. With
  `scan="full"` it rose from 0.32 s to 0.44 s a document, and with `scan="off"` it fell.
- The trace takes about 21 to 26 KB a document.
- Memory at 1,000 documents is about 375 to 450 MB above the pipeline alone.

Not measured: 5,000 and 10,000 documents, a real embedding model, LlamaIndex, and Veil 1 Mini.

## The viewer

A trace of 1,003 steps (23.7 MB, `scan="off"`) was opened once with `complydoc ui`. The
Documents, Chunks, Cost and Dashboard pages and the open trace each settled in under 0.4 s,
with no task blocking the page for more than 80 ms. The 1,000 loader calls are shown as one
step that opens into a call for each file.

## Where the time goes

Single runs at 400 documents under `cProfile`, which itself adds time, so read these as shares.

| Setting | Closing the block | Largest parts |
| --- | ---: | --- |
| `scan="off", extracted_text=False` | 23 s | inspecting chunks 8.7 s, writing JSON 6.9 s, inspecting documents 6.8 s |
| `scan="off"` | 42 s | masking the page text kept in the report 18.5 s, inspecting chunks 8.4 s, writing JSON 7.4 s |
| `scan="patterns"` | 100 s | spaCy 43.9 s in 3,620 calls, looking again for a model that is not installed 13.0 s |

## Suggestions

1. **Remember that a name model is missing.** `_load_once` in
   `sensitive/detectors/token_classifier.py` is cached with `lru_cache`, which does not keep
   exceptions. Where the model or its extra is not installed, every text tries to load it
   again: 8,044 times for 400 documents, 13% of the time to close the block.
2. **Say what `scan="off"` still does, or do less.** The guide says it records counts,
   settings, timings and connections only. The report also keeps the page text, masked, and
   masking runs the detectors, name model included. `extracted_text=False` halves the time at
   1,000 documents (63 s to 30 s). The guide could recommend the two together for
   production, or `scan="off"` could leave the text out by default.
3. **Read names in batches.** spaCy is called for one text at a time, about nine times a
   document in this pipeline. `nlp.pipe` takes many texts at once. The gain is not measured.
