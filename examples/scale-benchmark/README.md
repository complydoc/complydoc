# Scale benchmark

Measures how long `complydoc audit` takes on a folder of N documents, and how much memory and
disk it uses. The folder is generated, so nothing is downloaded.

```bash
make -s bench-scale N=1000
```

or, without `make`:

```bash
uv run python examples/scale-benchmark/run.py --documents 1000
```

`JOBS=4` (`--jobs 4`) sets the number of workers, as in `complydoc audit --jobs`, and
`SEED=7` (`--seed 7`) generates another folder. OCR is off: every document has a text layer.

## The documents

A quarter each of text PDFs, PDFs with white-on-white text addressed to a model, PDFs with
identifiers, and DOCX files with identifiers. PDFs have one to three pages. The identifiers are
published test values. To keep the folder, write it yourself:

```bash
uv run python examples/scale-benchmark/make_corpus.py ./corpus --documents 1000
```

A seed always gives the same bytes, and a folder of 1,000 starts with the same documents as a
folder of 100.

## The result

| Field | What it is |
| --- | --- |
| `format` | Version of this format. It is raised when a field changes meaning. |
| `corpus` | Number of documents, seed, size in bytes, and a SHA-256 over names and contents. |
| `jobs` | The `--jobs` value asked for; `0` is automatic. |
| `seconds` | Time for the whole `complydoc audit` command, start-up included. |
| `documents_per_second` | `documents / seconds`. |
| `peak_memory_mb` | Highest resident memory of the audit and its workers together, in millions of bytes. |
| `report_mb` | Size of the report and the parts folder beside it, in millions of bytes. |
| `environment` | Versions and machine. `spacy` is `null` where name detection is not installed. |

Memory is read every 50 ms and added up over the processes, so a shorter peak can be missed,
and pages the processes share are counted once for each of them. Compare it between runs
rather than with the memory of a machine.

## Comparing two runs

```bash
git switch development
make -s bench-scale N=1000 > before.json
git switch my-branch
make -s bench-scale N=1000 > after.json
diff before.json after.json
```

1. `format`, `corpus`, `jobs` and `environment` must be the same in both. A different `sha256`
   means the two runs read different documents.
2. Run each side at least three times, alternating between them, on a machine doing nothing
   else. Compare the medians.
3. Count a change as real only when it is larger than the spread between runs of the same
   code.

`seconds` includes start-up, such as loading the name model in each worker. With few
documents that is most of the time, so compare runs of the same N, and use 1,000 or more.
