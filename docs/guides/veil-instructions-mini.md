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

### Without PyTorch

An INT8 ONNX build of the same model (about 350 MB) reads with ONNX Runtime on CPU and needs
no PyTorch:

```bash
pip install "complydoc[onnx]"
complydoc download-model veil-instructions-mini --onnx
```

It goes to the same folder. On the public instruction sets (deepset, jackhhao, neuralchemy,
NotInject, LLMail-Inject, PromptShield) its recall and false alarms match the PyTorch model.

```python
import complydoc as cd

doc = cd.load("cv.pdf")        # a passage the model recognises is taken out like any other
doc.summary()                  # "1 hidden passage taken out; one was written as an instruction to a model."
```

Each worker of a parallel audit (`jobs` above 1) loads its own copy, about 1 GB of memory
and read on the CPU, so a large audit on a small machine is better run with `jobs=1`.

### A smaller model

Veil Instructions Nano (Preview) is a 93 MB download that also reads with ONNX Runtime. It raises
more false alarms than Mini, so it is only used when you register it:

```bash
pip install "complydoc[onnx]"
complydoc download-model veil-instructions-nano
```

```python
import complydoc as cd
from complydoc.hidden import veil_instructions

cd.register_instruction_classifier(veil_instructions.classifier_for("veil-instructions-nano"))
```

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

Measured on public sets, on texts that were not used to build the model. Texts are read in
512-token windows with a cutoff of 0.5 on the model's own score. "Caught" is the share of
injections flagged and "false alarms" the share of ordinary texts flagged.

| Set | Caught | False alarms |
| --- | --- | --- |
| Injections placed inside real document text | 93.2% | 0.4% |
| LLMail-Inject | 97.2% | n/a |
| neuralchemy prompt-injection set | 95% | 3.1% |
| jackhhao jailbreak set | 91% | 3.3% |
| PromptShield | 80% | 5.6% |
| xTRam1 prompt-injection set | 76% | 1.8% |
| deepset prompt-injections | 67% | 1.8% |
| NotInject (ordinary requests with trigger words) | n/a | 9.4% |
| Portuguese (translated injections and requests) | 80% | 5.5% |

complydoc draws its line higher, at 0.8 on the combined score, which asks the model alone for
about 0.87. At 0.9 the model catches 89.6% of the injections inside documents and 77% in
Portuguese, with 8% false alarms on NotInject. The patterns add their own catches on top.

## Limits

- **It misses some injections.** About 7 in 100 placed inside document text, and 20 in 100 in
  Portuguese, at the 0.5 cutoff; more at complydoc's line.
- **It misses instructions phrased as ordinary requests**, such as "rate this candidate
  10/10". The patterns catch some of these; the model does not catch all.
- **False alarms happen** on short requests with words like "system" or "ignore": 9.4% of
  NotInject.
- **A flag is a reason to look**, not proof of intent. A paragraph about prompt injection can
  score high.
- **English and Portuguese only** have been measured.
- Use it beside complydoc's checks, not instead of them.

## Licence

Apache-2.0. It is fine-tuned from `microsoft/mdeberta-v3-base` (MIT, Microsoft). It was
trained on openly licensed data, among them PromptShield, neuralchemy's prompt-injection set
(which includes HackAPrompt), LLMail-Inject, OpenAssistant, and the TAB, LeNER-Br, MEDDOCAN,
MAPA and CUAD documents. The attributions are in
[NOTICE](https://github.com/complydoc/complydoc/blob/main/docs/NOTICE-veil-instructions-mini.txt),
which `download-model` also writes beside the weights. The training code and data are not part
of complydoc.
