"""Veil Instructions Mini as the instruction classifier, once it is downloaded.

`complydoc download-model veil-instructions-mini` puts the model on this machine. From then
on every way of reading a document (`cd.load`, `cd.Gateway`, the audits, `complydoc check`,
`complydoc mcp`) asks it about the paragraphs the patterns did not already match, without the
caller registering anything. Without the model, or without `transformers` and `torch`,
nothing changes: the patterns answer alone. A classifier registered with
`cd.register_instruction_classifier` replaces it, and `register_instruction_classifier(None)`
turns it off.

The model reads a paragraph in windows of 512 tokens that overlap by 128, and the highest
window decides, so an instruction in the middle of a long paragraph is not lost to the cut.
Its raw score is divided by the temperature saved beside the weights, then combined with the
patterns by a fixed rule (`combine`), which is a calculation and not another model.

It runs inside the network guard and loads from the folder on disk only.
"""

from __future__ import annotations

import json
import logging
import math
import threading
from collections.abc import Callable
from multiprocessing import parent_process
from pathlib import Path
from typing import Any

from complydoc.sensitive import downloads

_log = logging.getLogger(__name__)

__all__ = ["MODEL", "WINDOW", "ModelReader", "combine", "default_classifier"]

MODEL = "veil-instructions-mini"
WINDOW = 512
OVERLAP = 128

PATTERN_SCORE = 0.95
"""What a paragraph that a pattern matches is worth on its own. The model cannot score it lower."""
ABSENT_PATTERNS = 0.4
"""The patterns ran and found nothing: weak evidence against."""
_SHRINK = {1: 0.85, 2: 0.95}
"""Fewer signals shrink the sum towards 0.5."""


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def combine(patterns: bool, model: float) -> float:
    """One score from the two signals: each adds its logit, and the sum shrinks a little.

    A match is strong evidence and no match is weak evidence. A paragraph a pattern matches
    never scores below `PATTERN_SCORE`.
    """
    z = (_logit(PATTERN_SCORE if patterns else ABSENT_PATTERNS) + _logit(model)) * _SHRINK[2]
    score = 1 / (1 + math.exp(-z))
    return max(score, PATTERN_SCORE) if patterns else score


class ModelReader:
    """The model in `folder`, scoring a text as the highest P(injection) over its windows."""

    def __init__(self, folder: Path) -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True)
        self._model = (
            AutoModelForSequenceClassification.from_pretrained(str(folder), local_files_only=True)
            .float()
            .to("cuda" if torch.cuda.is_available() and parent_process() is None else "cpu")
            .eval()
        )
        meta = folder / "train-meta.json"
        settings: dict[str, Any] = json.loads(meta.read_text("utf-8")) if meta.is_file() else {}
        self._temperature = float(settings.get("temperature", 1.0))
        self._lock = threading.Lock()

    def __call__(self, text: str, batch: int = 16) -> float:
        tok = self._tokenizer
        ids = tok(text, add_special_tokens=False, truncation=False)["input_ids"]
        body = WINDOW - 2
        step = body - OVERLAP
        windows: list[list[int]] = []
        position = 0
        while True:
            windows.append([tok.cls_token_id, *ids[position : position + body], tok.sep_token_id])
            if position + body >= len(ids):
                break
            position += step
        best = 0.0
        torch = self._torch
        with self._lock, torch.no_grad():
            for start in range(0, len(windows), batch):
                chunk = windows[start : start + batch]
                longest = max(len(w) for w in chunk)
                pad = tok.pad_token_id if tok.pad_token_id is not None else 0
                device = self._model.device
                inputs = torch.tensor(
                    [w + [pad] * (longest - len(w)) for w in chunk], device=device
                )
                mask = torch.tensor(
                    [[1] * len(w) + [0] * (longest - len(w)) for w in chunk], device=device
                )
                logits = self._model(input_ids=inputs, attention_mask=mask).logits.float()
                best = max(best, float((logits / self._temperature).softmax(-1)[:, 1].max()))
        return best


def _patterns() -> Callable[[str], bool]:
    from complydoc.config.loader import load_config
    from complydoc.hidden.instructions import matcher_for

    matcher = matcher_for(load_config().hidden.instructions)
    return lambda text: bool(matcher.find(text))


_reader: tuple[Path, ModelReader] | None = None
_reader_lock = threading.Lock()


def _read_with(folder: Path) -> ModelReader:
    global _reader
    current = _reader
    if current is not None and current[0] == folder:
        return current[1]
    with _reader_lock:
        if _reader is None or _reader[0] != folder:
            _reader = (folder, ModelReader(folder))
        return _reader[1]


def default_classifier() -> Callable[[str], float] | None:
    """The classifier of the downloaded model, or None when there is nothing to read with.

    None when the model is not downloaded, when `transformers` or `torch` is missing, or when
    the folder cannot be loaded. It never raises and never downloads.
    """
    folder = downloads.installed_path(MODEL)
    if folder is None:
        return None
    try:
        reader = _read_with(folder)
    except Exception:
        _log.debug("could not load %s from %s", MODEL, folder, exc_info=True)
        return None
    matches = _patterns()

    def classify(text: str) -> float:
        return combine(matches(text), reader(text))

    return classify
