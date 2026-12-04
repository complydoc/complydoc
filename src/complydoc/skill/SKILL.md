---
name: complydoc
description: Observe AI ingestion pipelines and check documents offline before they reach an LLM: a trace of each loading, splitting and embedding step, what processing them would cost, how reliably their text can be read, which personal and financial identifiers they hold (national IDs across Europe, the Americas, India and Australia, payment cards, IBANs, bank details, names), and whether anything hidden in them is addressed to a model (white or invisible text, prompt injection). Use when asked what documents would cost to process with an LLM, how ready they are to extract from, whether a folder contains personal data or hidden instructions, which document loader or parser reads a folder best, what a LangChain or LlamaIndex ingestion pipeline did to the documents and sent to an embedding API, to gate documents in CI with a policy, or to make masked copies before sending them anywhere. Runs locally; no document content leaves the machine unless a hosted classifier is explicitly requested.
---

# complydoc

`complydoc` checks a folder of documents, or the output of a document loader, before
it is sent to a model. It reports four things: what processing it would cost, how
reliably text can be read off each page, which personal and financial identifiers it
contains, and whether any text in it is hidden from a reader or addressed to a model.
A network guard blocks outbound connections for the whole run, so it is safe to run on
material that must not leave the machine.

## Running it

```bash
complydoc audit <path> --print-json
```

`--print-json` puts the report on stdout and nothing else. `complydoc` with no arguments audits the current directory and takes no path; use `complydoc audit <path>` for anything else. Exit code 0 means the run completed; a run that finds problems still exits 0 and the findings are in the JSON.

### Flags that change what leaves the machine or the report

Do not pass these unless the user asked for exactly that:

- `--classifier jev` sends the passages it judges to api.typesafe.ai. The run says so,
  and `run.content_sent_to` names the host. Everything else stays local.
- `complydoc assist` sends a finished report to a hosted chat model: its findings, signals,
  loaders and costs, with the page pictures and page text held back. It is a separate
  command, never part of an audit, and the quick wins in `quick_wins[]` are computed
  locally without it.
- `--reveal` writes identifiers unmasked into the findings, the page text and
  `--save-text` files.
- `--page-images` adds a picture of every page to the report. A picture shows
  every value on the page, so the report then holds them all.

## What is easy to get wrong

**Zero is not always zero.** A page in `sensitive.unreadable_pages` was never read. A
category in `aggregate.categories_not_scanned` was never searched for, which on an
install without a name model includes person and organisation names. Both report zero and
neither is an all-clear. Say so when reporting a clean result, and point at
`complydoc doctor`, which prints the command that adds the missing part.

**Masking is only as good as detection.** Every value that was found is masked in the
findings, the page text and saved text. A value detection missed, most often a name,
is still in the page text. Quote `masked` values only. `--no-extracted-text` produces a
report with no document text at all, which is the safer choice when the report will be
shared.

**Hidden-content checks do not read images.** Text inside a picture, which a vision model
reads, is not checked. Instruction patterns cover English and six other European
languages; other wording is found only with a classifier.

**A price is either verified or imported.** A few models carry a price verified against
the provider's page; the rest come from a third-party table and are unchecked, which
`limitations[]` notes under `Price provenance`. Include that caveat when quoting a figure.

**Costs are input tokens only.** Output cost depends on the prompt, which complydoc
cannot know, so the real bill is higher.

**A sampled run does not describe the folder.** When `run.sampled_from` is set, every
total, monthly figure and count covers only the documents that were read. Report them as
a sample of that many out of `run.sampled_from`.

**Timing is local only.** `seconds_per_document` is the cost of reading and analysing a
document on this machine, before anything reaches a model.

## Reporting back

Lead with the figures a decision rests on: cost per 1,000 documents, the readiness
score, how many documents hold identifiers, and whether any hidden instruction was found.
Then name anything in `limitations[]` marked `important`, because those are the things
that would change the conclusion. Never print identifier values.
