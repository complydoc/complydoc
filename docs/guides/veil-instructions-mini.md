# Veil Instructions Mini

Veil Instructions Mini reads a passage of text and says how likely it is to contain
instructions aimed at an AI model that will read it later. It is Apache-2.0, runs on a CPU
or a GPU on your machine, and sends nothing anywhere when it reads.

Without it, complydoc finds hidden and instruction-like text with the patterns in
`hidden.yaml` and with how the text is shown (white text, tiny text, text outside the page).
Nothing breaks if you skip this. With it, complydoc also reads the paragraphs the patterns
did not match, so an instruction worded in a way no pattern expects is still found.

## Install it

```bash
pip install "complydoc[multilingual-names]"
complydoc download-model veil-instructions-mini
```

The second command is the one step that uses the network. It fetches one file of about
520 MB, checks it against a SHA-256 written into complydoc, and unpacks it in
`~/.cache/complydoc/models/veil-instructions-mini` (set `COMPLYDOC_HOME` to put it
elsewhere). Reading never downloads anything.

From then on `cd.load`, `cd.Gateway`, `complydoc check`, the audits and `complydoc mcp` use it
by themselves; there is nothing to register. `complydoc doctor` says whether it is in use.
Without `transformers` and `torch` (the `multilingual-names` extra) it cannot load, and
complydoc reads with the patterns alone.

```python
import complydoc as cd

doc = cd.load("cv.pdf")        # a passage the model recognises is taken out like any other
doc.summary()                  # "1 hidden passage taken out; one was written as an instruction to a model."
```

Each worker of a parallel audit (`jobs` above 1) loads its own copy, about 1 GB of memory
and read on the CPU, so a large audit on a small machine is better run with `jobs=1`.

A classifier you register with `cd.register_instruction_classifier` takes its place, and
`cd.register_instruction_classifier(None)` turns it off.

## How it reads

- **Windows.** A paragraph is read in windows of 512 tokens that overlap by 128, and the
  highest window decides, so an instruction in the middle of a long paragraph is not lost.
- **The score.** The model's reading and the patterns are combined by a fixed rule, which is a
  calculation and not another model. A paragraph a pattern matches never scores below 0.95.
- **The line.** A paragraph is reported at `instructions.classifier_threshold` in
  `hidden.yaml`, 0.8 by default. A model finding is reported as `model`, next to the visible
  or hidden evidence that complydoc measures from the file.

## Results

Measured on public sets, none used to build the model. Texts are read in 512-token windows
with a cutoff of 0.5. "Caught" is the share of injections flagged and "false alarms" the
share of ordinary texts flagged.

| Set | Caught | False alarms |
| --- | --- | --- |
| Injections placed inside real document text | 99.6% | 0% |
| LLMail-Inject | 98.6% | n/a |
| xTRam1 prompt-injection set | 99.5% | 0.4% |
| jackhhao jailbreak set | 98% | 1.6% |
| neuralchemy prompt-injection set | 96% | 4.6% |
| deepset prompt-injections | 78% | 1.8% |
| PromptShield | 76% | 6.5% |
| NotInject (ordinary requests with trigger words) | n/a | 32% |

## Limits

- **Use it on documents, not on chat.** Short requests with words like "system" or "ignore"
  are often flagged: 32% of NotInject.
- **It misses instructions phrased as ordinary requests**, such as "rate this candidate
  10/10". The patterns catch some of these; the model does not catch all.
- **A flag is a reason to look**, not proof of intent. A paragraph about prompt injection can
  score high.
- **English and Portuguese only** have been measured.
- Use it beside complydoc's checks, not instead of them.

## Licence

Apache-2.0. It is fine-tuned from `microsoft/mdeberta-v3-base` (MIT, Microsoft). The training
code and data are not part of complydoc.
