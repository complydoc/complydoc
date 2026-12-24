# MCP server load benchmark

Measures startup time, cold and repeated tool latencies (p50/p95), pipelined request queuing,
process RSS memory, and 60-second client timeout hits for `complydoc mcp --folder <dir>` across
1,000, 5,000, and 10,000 generated documents.

Reuses `examples/scale-benchmark/make_corpus.py` for deterministic synthetic PDF/DOCX corpora
and speaks JSON-RPC 2.0 over stdio using only the Python standard library.

## Run

```bash
uv run python examples/mcp-load-benchmark/run.py --sizes 1000,5000,10000
```

Flags:

- `--sizes`: comma-separated document counts (default: `1000,5000,10000`).
- `--seed`: seed passed to `make_corpus.py` (default: `0`).
- `--skip-heavy`: skip `search_documents` and `check_folder` for a quick smoke check.

Output is JSON printed to stdout with format version, corpus byte size and SHA-256,
environment metadata, startup time, RSS snapshots, per-tool latency stats, and burst timings.

## Baseline results (`complydoc 0.8.10`)

Machine: Linux 7.0.0 x86_64 (`glibc 2.43`), Python `3.13.12`, 12 CPUs, `--seed 0`,
no name model loaded.

| Metric | 1,000 docs | 5,000 docs | 10,000 docs |
| --- | ---: | ---: | ---: |
| Corpus size (MB) | `4.97` | `25.24` | `50.35` |
| Startup (`initialize`, ms) | `298.5` | `297.9` | `301.0` |
| RSS after startup (MiB) | `63.8` | `63.8` | `63.9` |
| RSS after `list_documents` (MiB) | `93.9` | `99.6` | `104.7` |
| Peak RSS (MiB) | `256.9` | `258.5` | `263.4` |
| `list_documents` cold p50 / p95 (ms) | `23.5` / `145.0` | `116.9` / `207.7` | `233.8` / `332.2` |
| `list_documents` warm p50 / p95 (ms) | `44.0` / `47.5` | `113.7` / `115.1` | `234.0` / `249.7` |
| `check_document` cold p50 / p95 (ms) | `178.9` / `651.0` | `163.6` / `629.8` | `168.3` / `616.5` |
| `check_document` warm p50 / p95 (ms) | `0.51` / `0.67` | `0.47` / `0.56` | `0.37` / `0.49` |
| `open_document` cold p50 / p95 (ms) | `209.8` / `320.7` | `274.9` / `399.2` | `260.1` / `360.4` |
| `open_document` warm p50 / p95 (ms) | `0.55` / `0.68` | `0.47` / `0.54` | `0.19` / `0.35` |
| `open_document` after `check_document` p50 (ms) | `0.55` | `0.31` | `0.38` |
| `search_documents` cold (s, `MAX_FOLDER=200`) | `39.37` | `37.87` | `39.07` |
| `search_documents` warm (ms) | `71.6` | `234.4` | `304.0` |
| `check_folder` cold* (ms, warm `Reader` cache) | `66.6` | `127.5` | `252.7` |
| `check_folder` warm (ms) | `49.3` | `129.4` | `254.6` |
| Pipeline burst (5 reqs, total ms) | `108.2` | `359.6` | `765.5` |
| Tool calls over 60s | `0` | `0` | `0` |

*\*`search_documents` ran immediately before `check_folder`, so it populated `Reader`'s cache for
the first 200 documents. Running `check_folder` first on a cold folder pays the same ~38–39 s
reading cost.*

Corpus SHA-256s (`--seed 0`):

- 1,000 docs: `d913bf9cd46fc73868d91bbec465687ed1006007a603755ca1cbc7a9f9730cfa`
- 5,000 docs: `88e8e4755875bf00d17ec46cdefc2eb3553a13115709713c9e79db24d4d1775a`
- 10,000 docs: `b93e484a6f3cb082035eada04f9007ff4c1f1d3a7067b878cc50e9c384917a49`

## Findings and suggestions

1. **Per-document caching works well.** Repeated `check_document` and `open_document` calls
   (and `open_document` right after `check_document`) drop from `163–275 ms` cold to
   `0.19–0.55 ms` warm (>300× faster).
2. **Cache the directory listing (biggest easy win).** `Server.documents()` calls
   `discover(root, recurse=True)` and sorts on every call. Warm `list_documents` is no faster
   than cold and scales linearly with folder size (`44 ms` at 1k → `114 ms` at 5k → `234 ms`
   at 10k). The same scan dominates warm `check_folder` (`49 → 129 → 255 ms`) and the
   5-request pipeline burst (`108 → 360 → 766 ms`). Caching the listing per folder (invalidated
   on folder add/remove, directory mtime, or a short TTL) would make paging and warm folder
   calls effectively constant-time.
3. **Cold 200-document scans are close to the 60 s client timeout.** Even on small 1–3 page
   synthetic files with no name model, cold `search_documents` takes `37.9–39.4 s` for
   `MAX_FOLDER=200` docs (63–66% of a 60 s timeout). Larger PDFs or enabling the name model
   will push both `search_documents` and `check_folder` past 60 s. Reading files concurrently
   (bounded thread/process pool) and emitting MCP progress notifications or returning partial
   results would avoid silent timeouts.
4. **Bound `Reader`'s in-memory cache.** Peak RSS stays flat (`257–263 MiB`) across 1k→10k
   only because `MAX_FOLDER=200` caps how many documents are read in a bulk call (~160 MiB for
   ~200 cached documents). Adding an LRU/byte cap will keep memory predictable in long sessions
   that open many distinct documents.
