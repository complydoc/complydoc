"""Shared ONNX Runtime helpers for PyTorch-free local model inference."""

from __future__ import annotations

import importlib.util
import json
import os
from multiprocessing import parent_process
from pathlib import Path
from typing import Any

import numpy as np

__all__ = [
    "has_onnx_artifacts",
    "has_torch_weights",
    "load_fast_tokenizer",
    "load_onnx_session",
    "log_softmax_np",
    "onnx_runtime_available",
    "run_onnx",
    "should_use_onnx",
    "softmax_np",
]

_TORCH_WEIGHT_FILES = (
    "model.safetensors",
    "pytorch_model.bin",
    "model.safetensors.index.json",
    "pytorch_model.bin.index.json",
    "adapter_config.json",
)


def has_onnx_artifacts(folder: Path) -> bool:
    return (
        folder.is_dir()
        and (folder / "model.onnx").is_file()
        and (folder / "tokenizer.json").is_file()
        and (folder / "config.json").is_file()
    )


def has_torch_weights(folder: Path) -> bool:
    return any((folder / name).is_file() for name in _TORCH_WEIGHT_FILES)


def onnx_runtime_available() -> bool:
    return (
        importlib.util.find_spec("onnxruntime") is not None
        and importlib.util.find_spec("tokenizers") is not None
    )


def _gpu_available() -> bool:
    if parent_process() is not None:
        return False
    if importlib.util.find_spec("torch") is None:
        return False
    import torch

    if torch.cuda.is_available():
        return True
    mps = getattr(torch.backends, "mps", None)
    return bool(mps is not None and mps.is_available())


def should_use_onnx(folder: Path) -> bool:
    """Choose ONNX Runtime over PyTorch for a local model folder.

    - ``COMPLYDOC_MODEL_BACKEND`` (``auto``, ``onnx``, ``torch``) overrides auto-selection.
    - In ``auto``: use ONNX when only ONNX weights exist, or on CPU / worker / PyTorch-free
      installs when ``onnxruntime`` + ``tokenizers`` are available. When both ONNX and
      PyTorch weights exist and CUDA/MPS is available in the main process, keep PyTorch.
    """
    choice = os.environ.get("COMPLYDOC_MODEL_BACKEND", "auto").strip().lower()
    if choice == "torch":
        return False
    if choice == "onnx":
        if not has_onnx_artifacts(folder):
            raise FileNotFoundError(
                f"ONNX artifacts (model.onnx, tokenizer.json, config.json) not found in {folder}"
            )
        return True
    if not has_onnx_artifacts(folder):
        return False
    if not has_torch_weights(folder):
        return True
    if not onnx_runtime_available():
        return False
    return not _gpu_available()


def load_onnx_session(model_path: Path, threads: int | None = None) -> tuple[Any, set[str]]:
    import onnxruntime as ort  # type: ignore[import-untyped]

    opts = ort.SessionOptions()
    n_threads = threads if threads is not None else min(4, os.cpu_count() or 1)
    opts.intra_op_num_threads = max(1, int(n_threads))
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    sess = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
    input_names = {inp.name for inp in sess.get_inputs()}
    return sess, input_names


def load_fast_tokenizer(folder: Path) -> tuple[Any, int, int | None, int | None]:
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tok.no_padding()
    tok_cfg_path = folder / "tokenizer_config.json"
    tok_cfg = json.loads(tok_cfg_path.read_text(encoding="utf-8")) if tok_cfg_path.is_file() else {}
    cfg_path = folder / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}

    def _tok_id(key: str, fallback_token: str, fallback_id: int | None = None) -> int | None:
        token = tok_cfg.get(key)
        if isinstance(token, dict):
            token = token.get("content")
        if isinstance(token, str):
            tid = tok.token_to_id(token)
            if tid is not None:
                return int(tid)
        tid = tok.token_to_id(fallback_token)
        if tid is not None:
            return int(tid)
        return fallback_id

    pad_default = cfg.get("pad_token_id")
    pad_id = _tok_id("pad_token", "[PAD]", int(pad_default) if pad_default is not None else 0)
    cls_id = _tok_id("cls_token", "[CLS]", cfg.get("bos_token_id"))
    sep_id = _tok_id("sep_token", "[SEP]", cfg.get("eos_token_id"))
    return tok, int(pad_id if pad_id is not None else 0), cls_id, sep_id


def run_onnx(sess: Any, input_names: set[str], ids: np.ndarray, mask: np.ndarray) -> np.ndarray:
    feeds: dict[str, np.ndarray] = {"input_ids": ids, "attention_mask": mask}
    if "token_type_ids" in input_names:
        feeds["token_type_ids"] = np.zeros_like(ids)
    return np.asarray(sess.run(None, feeds)[0], dtype=np.float32)


def log_softmax_np(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=-1, keepdims=True)
    return np.asarray(
        shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True)), dtype=np.float32
    )


def softmax_np(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return np.asarray(exps / exps.sum(axis=-1, keepdims=True), dtype=np.float32)
