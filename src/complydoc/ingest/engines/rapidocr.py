"""RapidOCR on ONNX Runtime: the default.

Pip-installable, models bundled, no system binary to install, and no network
access at any point — which is why it is the one complydoc ships with.
"""

from __future__ import annotations

import atexit
import sys
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from complydoc.ingest.engines.base import Recognised
from complydoc.ingest.engines.registry import register
from complydoc.utils.install import extra_hint

if TYPE_CHECKING:  # pragma: no cover - typing only
    from PIL.Image import Image

_IMPORT_ERROR: str | None = None
_threads: int | None = None


@lru_cache(maxsize=1)
def _pipeline() -> Any | None:
    global _IMPORT_ERROR
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        _IMPORT_ERROR = str(exc)
        return None
    # One text line per recognition call. Lines are batched by default, and each
    # batch is padded to its widest line, so a page of mixed line lengths spends
    # most of its time on padding: 1.2s a page against 2.0s on eleven cores.
    options: dict[str, int] = {"rec_batch_num": 1}
    if _threads is not None:
        options |= {"intra_op_num_threads": _threads, "inter_op_num_threads": _threads}
    try:
        built = RapidOCR(**options)
    except Exception as exc:  # pragma: no cover - engine init is environment-specific
        _IMPORT_ERROR = f"RapidOCR failed to initialise: {exc}"
        return None
    # Registered where the native threads are created, so no import is needed
    # during interpreter shutdown.
    atexit.register(release)
    return built


def release() -> None:
    """Drop the engine before the interpreter tears itself down.

    It holds native ONNX Runtime threads. Letting those be collected during
    interpreter shutdown occasionally aborts the process with a mutex error
    after the work has already finished — exit 134 on a run that had already
    succeeded.
    """
    _pipeline.cache_clear()


@register
class RapidOcrEngine:
    id = "rapidocr"
    name = "rapidocr-onnxruntime"

    def available(self) -> bool:
        return _pipeline() is not None

    def installed(self) -> bool:
        """Whether the package is there, without starting the engine.

        `available` loads the models to be sure they load, which takes over a second:
        right before a page is read, and too much to say only whether OCR is there.
        """
        import importlib.util

        return importlib.util.find_spec("rapidocr_onnxruntime") is not None

    def unavailable_reason(self) -> str | None:
        if self.available():
            return None
        if sys.version_info >= (3, 13) and not self.installed():
            return (
                "RapidOCR has no release for Python 3.13 yet, so the OCR extra installs "
                "without it. Use Tesseract instead: install the tesseract binary, then "
                "uv pip install pytesseract, and pass --ocr-engine tesseract"
            )
        return (
            "the optional OCR extra is not installed "
            f"({extra_hint('ocr')})"
            f"{f' [{_IMPORT_ERROR}]' if _IMPORT_ERROR else ''}"
        )

    def set_threads(self, count: int | None) -> None:
        global _threads
        if count != _threads:
            _pipeline.cache_clear()
        _threads = count

    def read(self, image: Image) -> Recognised:
        pipeline = _pipeline()
        if pipeline is None:
            return Recognised("", None, 0)
        import numpy as np

        array = np.asarray(image.convert("RGB"))
        # The angle classifier turns each line it thinks is upside down. On a clean
        # upright scan it turns some of them anyway, recognition then reads nothing and
        # the line is dropped without a trace: two whole lines of a complaint's first
        # page. Pages are read upright first; the classifier gets its say only when that
        # reading is poor, as on a page scanned upside down, and the better one is kept.
        upright = _reading(pipeline, array, use_cls=False)
        if upright.text and (upright.confidence or 0.0) >= _UPRIGHT_ENOUGH:
            return upright
        turned = _reading(pipeline, array, use_cls=True)
        return max((upright, turned), key=_weight)


_UPRIGHT_ENOUGH = 0.8
"""Mean line confidence above which an upright reading is not read again with the classifier."""


def _weight(reading: Recognised) -> float:
    return len(reading.text) * (reading.confidence or 0.0)


def _reading(pipeline: Any, array: Any, *, use_cls: bool) -> Recognised:
    try:
        result, _ = pipeline(array, use_cls=use_cls)
    except Exception:  # pragma: no cover - a bad page should not kill the run
        return Recognised("", None, 0)
    if not result:
        return Recognised("", None, 0)

    lines = [str(item[1]) for item in result if len(item) > 1]
    scores = [
        float(item[2]) for item in result if len(item) > 2 and isinstance(item[2], int | float)
    ]
    return Recognised(
        text="\n".join(lines),
        confidence=round(sum(scores) / len(scores), 3) if scores else None,
        boxes=len(lines),
    )
