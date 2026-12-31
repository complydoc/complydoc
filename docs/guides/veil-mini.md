# Veil 1 Mini

Veil 1 Mini is a small multilingual model that finds people and organisations in
documents. It is Apache-2.0, runs on a CPU, and runs on your machine: nothing is sent
anywhere when it reads.

complydoc reads names with it by default as soon as it is on the machine. Without it,
complydoc falls back to the other name models, so nothing breaks if you skip this.

## Install it

```bash
pip install "complydoc[multilingual-names]"
complydoc download-model veil-mini
```

The second command is the one step that uses the network. It fetches one file of about
450 MB, checks it against a SHA-256 written into complydoc, and unpacks it in
`~/.cache/complydoc/models/veil-mini` (set `COMPLYDOC_HOME` to put it elsewhere).
Scans never download anything: once it is here they read offline.

`complydoc doctor` says which model answers for names.

### Without PyTorch

For CPU-only machines, workers and containers there is an INT8 ONNX build of the same
model (about 305 MB). It reads with ONNX Runtime and needs no PyTorch:

```bash
pip install "complydoc[onnx]"
complydoc download-model veil-mini --onnx
```

It goes to the same folder, so nothing else changes. On the public PII benchmarks (PIIMB,
SPY, TAB, MEDDOCAN) it scores within 0.3 points of F1 of the PyTorch model. Set `COMPLYDOC_MODEL_BACKEND=torch`
to read with PyTorch instead when both are installed.

### A smaller model

Veil 1 Nano is a 102 MB download trained to copy Mini. It reads with ONNX Runtime, in well under
half the time:

```bash
pip install "complydoc[onnx]"
complydoc download-model veil-nano
```

complydoc uses it by itself when Mini is not on the machine. When both are, Mini reads.

It reads the Latin alphabet only. **In Greek, Cyrillic, Arabic or Chinese text it finds no names,
and nothing in the result says so.** Use Mini for those documents.

| | Nano | Mini |
| --- | --- | --- |
| Download | 102 MB | 305 MB |
| PIIMB, F1 | 72.5 | 71.9 |
| PIIMB, harmless text flagged | 2.4% | 2.3% |
| SPY, F1 | 51.7 | 55.4 |

PIIMB is six public sets of personal data in several languages. SPY is 600 legal and medical
texts in English, where Mini is better. Mini's scores are those of the PyTorch model.

## What it reads

The model tags nine kinds of text: people, organisations, addresses, dates, identifiers,
contact details, amounts, quasi-identifiers and secrets. complydoc's shipped
configuration uses it for `person_name` and `organisation_name`, which is where a
statistical model helps most. Identifiers with a check digit, such as an IBAN or a
NIF, stay with complydoc's own checks, which are exact.

It was trained on Portuguese, English, Spanish, French, German, Italian and Dutch
documents: contracts, court rulings, letters, statements, invoices and clinical notes.

## Use it somewhere else

Point any category that uses the `token_classifier` detector at it by name:

```yaml
sensitive:
  categories:
    person_name:
      model:
        name: veil-mini
        entity_labels: [PERSON]
```

Or point `name` at a folder holding any model with the same kind of labels.

## Limits

It is a statistical model. Expect misses and false positives, more on layouts it has not
seen, such as scans, forms and tables run together. Use it beside complydoc's checks, not
instead of them, and do not rely on it alone to anonymise a document.

## Licence

Apache-2.0. Mini is fine-tuned from `microsoft/mdeberta-v3-base` (MIT, Microsoft), and Nano is
trained from Mini on the same kinds of documents. They were trained on openly licensed and
synthetic documents, among them MAPA, German LER, MEDDOCAN, CUAD and MultiCoNER v2 (CC BY 4.0),
TAB and LeNER-Br (MIT), Gretel's synthetic finance documents (Apache-2.0), court and
official-gazette open data from Portugal, France, Spain and the Netherlands under their reuse
terms, and public SEC EDGAR filings.
The training code and data are not part of complydoc.
