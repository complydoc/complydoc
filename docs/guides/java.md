# From Java

[complydoc4j](https://github.com/complydoc/complydoc4j) is complydoc for Java. It audits a
folder of documents, or observes a LangChain4j ingestion, and writes the same report JSON
as complydoc. So `complydoc ui` opens a Java run, `complydoc check` runs your policies on it,
and the GitHub Action reads it.

It reads the same `sensitive.yaml` and `hidden.yaml` this package ships, byte for byte. Its
answers are checked against this package's on every change to either project.

## Observe a LangChain4j ingestion

Change `EmbeddingStoreIngestor.builder()` to `observation.ingestor()`:

```java
try (Observation observation = Observation.start("contracts-ingest")) {
    List<Document> documents = observation.load("FileSystemDocumentLoader",
            () -> FileSystemDocumentLoader.loadDocuments(folder, parser));
    observation.ingestor()
            .documentSplitter(DocumentSplitters.recursive(800, 80))
            .embeddingModel(model)
            .embeddingStore(store)
            .build()
            .ingest(documents);
}
```

Each loader, transformer, splitter, embedding call and store becomes a stage, as in
[Observe a pipeline](/docs/guides/observe-a-pipeline/). When the block closes,
the report is written to `.complydoc/contracts-ingest-<time>.json`. Run `complydoc ui` in
the same folder to open it.

## Audit a folder, OCR and reader comparison

```java
Report report = Complydoc4j.audit(Path.of("contracts"));
Report withOcr = Complydoc4j.audit(Path.of("contracts"),
        Complydoc4j.AuditOptions.defaults().withOcr(true));
Complydoc4j.write(report, Path.of(".complydoc/contracts.json"));
```

It reads PDF, Word, Excel, PowerPoint, HTML, email, text and Markdown files, and checks each
one for:

- identifiers, validated and masked as here (plus names and organisations when `complydoc4j-onnx`
  loads the Veil 1 Mini ONNX model via `Veil.useInstalled()`);
- text the file's formatting hides: white, under 1pt, off the page, in an invisible
  render mode or under an image in a PDF; hidden runs in Word; hidden sheets, rows, columns
  and cells in Excel; hidden slides and shapes off the slide in PowerPoint; hidden styles
  and comments in HTML, email and Markdown;
- passages written as instructions to a model (including Veil Instructions Mini via
  `complydoc4j-onnx`);
- cost estimates, readiness signals, learned page routing and the folder's
  [evals file](/docs/guides/evals/), scored as complydoc scores them.

To compare two Java readers (or a Java reader against a Python report loaded via
`Complydoc4j.readingsFromReport(path)`), pass them to `Complydoc4j.compare(...)` and open
the written report in `complydoc ui` to view the side-by-side diff.

## What is the same, and what differs

The findings are the same. For the same document, both find the same identifiers, under
the same fingerprints, masked the same way. They find the same hidden passages for the
same reasons, and give an eval the same score. That makes `complydoc find` and an
ignore file work across reports from either.

What differs in Java:

- **Names and organisations (opt-in ONNX).** Add `complydoc4j-onnx` and call
  `Veil.useInstalled()` with the downloaded INT8 ONNX models (`complydoc download-model
  veil-mini --onnx`). Without a model, names are listed as not looked for.
- **Images and scanned PDFs (opt-in OCR).** By default, images are listed under `skipped` so
  audits stay free of native dependencies. Pass `AuditOptions.defaults().withOcr(true)` with
  `tesseract` on `PATH` (or supply a custom `Ocr` engine) to read images and scanned PDF pages.
- **Where an embedding call went.** `Observation` observes outbound URIs through a scoped
  `ProxySelector` wrapper (compatible with Java 17, 21 and 25) and merges them with endpoints
  read from component settings. Calls that bypass Java's default `ProxySelector` are not
  intercepted.
- **Part of routing.** Ruled-table detection and per-page reader selection (`routing.readers`)
  remain Python-only because their visual features depend on pdfium thumbnails.

`run.tool_version` starts with `complydoc4j`, so you can tell which project wrote a report.

## How the two are kept together

`src/scripts/java_conformance.py` runs this package over a set of fixtures and writes what
it answered:

- every validator's verdict on about 7,800 values;
- the scans, masking and hidden-text findings on each text fixture;
- the report `cd.observe` writes for a pipeline both projects build the same way;
- a security audit of a folder of PDF, Word and Excel files, with its evals.

complydoc4j's test suite has to give the same answers. CI runs it against each pull
request here, so a change on this side that complydoc4j has not followed shows up before
it is released.
