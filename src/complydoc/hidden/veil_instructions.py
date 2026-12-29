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
from collections import OrderedDict
from collections.abc import Callable, Sequence
from multiprocessing import parent_process
from pathlib import Path
from typing import Any

from complydoc.sensitive import downloads

_log = logging.getLogger(__name__)

__all__ = [
    "MODEL",
    "NANO_MODEL",
    "WINDOW",
    "ModelReader",
    "classifier_for",
    "combine",
    "default_classifier",
    "model_installed",
    "score_texts",
    "use_server",
]

MODEL = "veil-instructions-mini"
NANO_MODEL = "veil-instructions-nano"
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


def _best_device(torch: Any) -> str:
    if parent_process() is not None:
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return "mps"
    return "cpu"


class ModelReader:
    """The model in `folder`, scoring a text as the highest P(injection) over its windows."""

    def __init__(self, folder: Path) -> None:
        from complydoc.utils.onnx_runtime import (
            load_fast_tokenizer,
            load_onnx_session,
            should_use_onnx,
        )

        if should_use_onnx(folder):
            self._backend = "onnx"
            self._sess, self._input_names = load_onnx_session(folder / "model.onnx")
            self._fast_tok, self._pad_id, self._cls_id, self._sep_id = load_fast_tokenizer(folder)
            self._fast_tok.no_truncation()
        else:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            self._backend = "torch"
            self._torch = torch
            self._fast_tok = None
            if (folder / "tokenizer.json").is_file():
                try:
                    self._fast_tok, self._pad_id, self._cls_id, self._sep_id = load_fast_tokenizer(
                        folder
                    )
                    self._fast_tok.no_truncation()
                except Exception:
                    self._fast_tok = None
            if self._fast_tok is None:
                self._tokenizer = AutoTokenizer.from_pretrained(str(folder), local_files_only=True)
                self._pad_id = (
                    self._tokenizer.pad_token_id if self._tokenizer.pad_token_id is not None else 0
                )
                self._cls_id = self._tokenizer.cls_token_id
                self._sep_id = self._tokenizer.sep_token_id
            self._model = (
                AutoModelForSequenceClassification.from_pretrained(
                    str(folder), local_files_only=True
                )
                .float()
                .to(_best_device(torch))
                .eval()
            )

        meta = folder / "train-meta.json"
        settings: dict[str, Any] = json.loads(meta.read_text("utf-8")) if meta.is_file() else {}
        self._temperature = float(settings.get("temperature", 1.0))
        self._lock = threading.Lock()

    def score_many(self, texts: Sequence[str], batch: int = 16) -> list[float]:
        if not texts:
            return []
        is_onnx = getattr(self, "_backend", "torch") == "onnx"
        fast_tok = getattr(self, "_fast_tok", None)
        if fast_tok is not None:
            encoded = [e.ids for e in fast_tok.encode_batch(list(texts), add_special_tokens=False)]
            cls_id = self._cls_id
            sep_id = self._sep_id
            pad = self._pad_id
        else:
            tok = self._tokenizer
            encoded = tok(list(texts), add_special_tokens=False, truncation=False)["input_ids"]
            cls_id = getattr(self, "_cls_id", tok.cls_token_id)
            sep_id = getattr(self, "_sep_id", tok.sep_token_id)
            pad = getattr(self, "_pad_id", tok.pad_token_id if tok.pad_token_id is not None else 0)

        body = WINDOW - 2
        step = body - OVERLAP
        windows: list[list[int]] = []
        owners: list[int] = []
        for owner, ids in enumerate(encoded):
            position = 0
            while True:
                chunk_ids = ids[position : position + body]
                seq = (
                    ([cls_id] if cls_id is not None else [])
                    + chunk_ids
                    + ([sep_id] if sep_id is not None else [])
                )
                windows.append(seq)
                owners.append(owner)
                if position + body >= len(ids):
                    break
                position += step
        order = sorted(range(len(windows)), key=lambda i: len(windows[i]))
        best = [0.0] * len(texts)

        if is_onnx:
            import numpy as np

            from complydoc.utils.onnx_runtime import run_onnx, softmax_np

            with self._lock:
                for start in range(0, len(order), batch):
                    idxs = order[start : start + batch]
                    chunk = [windows[i] for i in idxs]
                    longest = max(len(w) for w in chunk)
                    inputs = np.full((len(chunk), longest), pad, dtype=np.int64)
                    mask = np.zeros((len(chunk), longest), dtype=np.int64)
                    for row_i, w in enumerate(chunk):
                        inputs[row_i, : len(w)] = w
                        mask[row_i, : len(w)] = 1
                    logits = run_onnx(self._sess, self._input_names, inputs, mask)
                    probs = softmax_np(logits / self._temperature)[:, 1].tolist()
                    for idx, prob in zip(idxs, probs, strict=True):
                        owner = owners[idx]
                        if prob > best[owner]:
                            best[owner] = float(prob)
            return best

        torch = self._torch
        with self._lock, torch.inference_mode():
            device = self._model.device
            for start in range(0, len(order), batch):
                idxs = order[start : start + batch]
                chunk = [windows[i] for i in idxs]
                longest = max(len(w) for w in chunk)
                inputs = torch.tensor(
                    [w + [pad] * (longest - len(w)) for w in chunk], device=device
                )
                mask = torch.tensor(
                    [[1] * len(w) + [0] * (longest - len(w)) for w in chunk], device=device
                )
                logits = self._model(input_ids=inputs, attention_mask=mask).logits.float()
                probs = (logits / self._temperature).softmax(-1)[:, 1].tolist()
                for idx, prob in zip(idxs, probs, strict=True):
                    owner = owners[idx]
                    if prob > best[owner]:
                        best[owner] = float(prob)
        return best

    def __call__(self, text: str, batch: int = 16) -> float:
        return self.score_many([text], batch=batch)[0]


def _patterns() -> Callable[[str], bool]:
    from complydoc.config.loader import load_config
    from complydoc.hidden.instructions import matcher_for

    matcher = matcher_for(load_config().hidden.instructions)
    return lambda text: bool(matcher.find(text))


_reader: tuple[Path, ModelReader] | None = None
_reader_lock = threading.Lock()
_server: Callable[[Sequence[str]], list[float]] | None = None


def use_server(score_many: Callable[[Sequence[str]], list[float]] | None) -> None:
    """Ask the audit's model server instead of loading a copy in this worker."""
    global _server
    _server = score_many


def model_installed() -> bool:
    return downloads.installed_path(MODEL) is not None


def _read_with(folder: Path) -> ModelReader:
    global _reader
    current = _reader
    if current is not None and current[0] == folder:
        return current[1]
    with _reader_lock:
        if _reader is None or _reader[0] != folder:
            _reader = (folder, ModelReader(folder))
        return _reader[1]


def warm_reader() -> None:
    """Load the local instruction model ahead of time, if installed, without raising."""
    if _server is not None:
        return
    folder = downloads.installed_path(MODEL)
    if folder is None:
        return
    try:
        _read_with(folder)
    except Exception:
        _log.debug("background load of %s failed", MODEL, exc_info=True)


def score_texts(texts: Sequence[str]) -> list[float]:
    """Score passages with the local model in this process (used by ModelServer)."""
    from complydoc.sensitive.registry import DetectorUnavailableError

    folder = downloads.installed_path(MODEL)
    if folder is None:
        raise DetectorUnavailableError(f"{MODEL} is not installed")
    try:
        reader = _read_with(folder)
    except Exception as exc:
        raise DetectorUnavailableError(f"Could not load {MODEL}") from exc
    # Workers probe availability with an empty batch. Actual scoring errors must
    # still count as failures in the report.
    return reader.score_many(texts) if texts else []


class _RemoteReader:
    def __init__(self, score_many: Callable[[Sequence[str]], list[float]]) -> None:
        self._score_many = score_many

    def score_many(self, texts: Sequence[str]) -> list[float]:
        return self._score_many(texts)

    def __call__(self, text: str) -> float:
        return self._score_many([text])[0]


_REMEMBERED_PASSAGES = 4096
"""Passages whose score is kept: a page's paragraphs come back in the chunks cut from it."""


class _CombinedClassifier:
    """Combines pattern matches and ModelReader scores, supporting single and batched calls."""

    def __init__(self, matches: Callable[[str], bool], reader: ModelReader | _RemoteReader) -> None:
        self._matches = matches
        self._reader = reader
        self._remembered: OrderedDict[str, float] = OrderedDict()
        self._lock = threading.Lock()

    def __call__(self, text: str) -> float:
        return self.score_many([text])[0]

    def score_many(self, texts: Sequence[str]) -> list[float]:
        with self._lock:
            known = {t: self._remembered[t] for t in texts if t in self._remembered}
        unread = [t for t in dict.fromkeys(texts) if t not in known]
        if unread:
            batch_fn = getattr(self._reader, "score_many", None)
            scores = batch_fn(unread) if callable(batch_fn) else [self._reader(t) for t in unread]
            read = {
                t: combine(self._matches(t), float(s)) for t, s in zip(unread, scores, strict=True)
            }
            known.update(read)
            with self._lock:
                self._remembered.update(read)
                while len(self._remembered) > _REMEMBERED_PASSAGES:
                    self._remembered.popitem(last=False)
        return [known[t] for t in texts]


def classifier_for(model_name: str = MODEL) -> Callable[[str], float] | None:
    """The classifier for a downloaded instruction model, or None when unavailable."""
    folder = downloads.installed_path(model_name)
    if folder is None:
        return None
    try:
        reader = _read_with(folder)
    except Exception:
        _log.debug("could not load %s from %s", model_name, folder, exc_info=True)
        return None
    return _CombinedClassifier(_patterns(), reader)


def default_classifier() -> Callable[[str], float] | None:
    """The classifier of the downloaded model, or None when there is nothing to read with.

    None when the model is not downloaded, when `transformers` or `torch` is missing, or when
    the folder cannot be loaded. It never raises and never downloads.
    """
    if _server is not None:
        return _CombinedClassifier(_patterns(), _RemoteReader(_server))
    return classifier_for(MODEL)
