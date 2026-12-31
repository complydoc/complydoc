"""Models complydoc can fetch for you, once, by name.

A scan never downloads anything: it runs inside the network guard. A model that is
wanted is fetched by `complydoc download-model NAME`, which is the one place here that
reaches a network, and only to the address in `MODELS`. The files go to a folder on
this machine and are checked against a SHA-256 before they are used.

A name such as `veil-mini` in a category's `model.name` is resolved here to that folder.
Anything else is left alone, so a path or a Hugging Face id works as before.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tarfile
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

__all__ = ["MODELS", "ModelSpec", "home", "install", "installed_path", "resolve"]


@dataclass(frozen=True)
class ModelSpec:
    name: str
    title: str
    url: str
    sha256: str
    size_mb: int
    licence: str
    folder: str
    """The folder inside the archive that holds the model."""
    notice: str = ""
    """Written beside the weights: who made the model, and under what licence."""
    after: str = ""
    """What the model does from now on, said when `download-model` finishes."""
    onnx_url: str = ""
    """The INT8 ONNX build of the same model, for `download-model NAME --onnx`."""
    onnx_sha256: str = ""
    onnx_size_mb: int = 0
    onnx_folder: str = ""
    onnx_after: str = ""
    """What the ONNX build does from now on, said when `download-model --onnx` finishes."""


_INSTRUCTIONS_NOTICE = """\
Veil Instructions Mini. Copyright 2026 Duarte Cardoso. Apache License 2.0
(https://www.apache.org/licenses/LICENSE-2.0).

Fine-tuned from microsoft/mdeberta-v3-base (MIT, Microsoft Corporation).

Training data (filtered, cut into passages, and in part machine-translated):

Under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), changes made:
- HackAPrompt, S. Schulhoff et al., 2023, as included in neuralchemy/Prompt-injection-dataset
- MEDDOCAN, M. Marimon et al., Barcelona Supercomputing Center, 2019
- MAPA anonymisation corpus, the MAPA project consortium
- CUAD, D. Hendrycks et al., The Atticus Project, 2021
- Translations made with OPUS-MT models, J. Tiedemann and S. Thottingal, University of Helsinki

Under Apache License 2.0:
- hendzh/PromptShield (D. Jacob et al., 2025)
- neuralchemy/Prompt-injection-dataset (NeurAlchemy; rows marked Research left out)
- deepset/prompt-injections
- jackhhao/jailbreak-classification
- yanismiraoui/prompt_injections
- OpenAssistant/oasst1 (LAION and the Open Assistant contributors)

Under the MIT License:
- microsoft/llmail-inject-challenge (Microsoft)
- Lakera/gandalf_ignore_instructions (Lakera)
- HarmBench rows included in neuralchemy/Prompt-injection-dataset
- Text Anonymization Benchmark (TAB), Norwegian Computing Center
- LeNER-Br

https://complydoc.io/docs/guides/veil-instructions-mini/
"""
"""The attributions the training data asks for, as in docs/NOTICE-veil-instructions-mini.txt."""


MODELS: dict[str, ModelSpec] = {
    "veil-mini": ModelSpec(
        name="veil-mini",
        title="Veil 1 Mini, a multilingual model for personal data (people, organisations)",
        url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-1-mini-0.8.0/veil-1-mini-v0.8.0.tar.gz"
        ),
        sha256="a3c6c4be2b0b5877f6cebc45e39fa93c0086acb4bba3f25e476e1f8f0ce42ce4",
        size_mb=449,
        licence="Apache-2.0",
        folder="veil-1-mini-v0.8",
        onnx_url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-1-mini-onnx-0.8.0/veil-1-mini-v0.8-onnx.tar.gz"
        ),
        onnx_sha256="0d3986d2229b40c368b07ba61776b9f5faa7d5930f19563c32673ec34e2ed467",
        onnx_size_mb=305,
        onnx_folder="veil-1-mini-v0.8-onnx",
        notice=(
            "Veil 1 Mini. Copyright 2026 Duarte Cardoso. Apache License 2.0\n"
            "(https://www.apache.org/licenses/LICENSE-2.0).\n\n"
            "Fine-tuned from microsoft/mdeberta-v3-base (MIT, Microsoft Corporation).\n"
            "Trained on openly licensed and synthetic documents; the sources and their licences\n"
            "are listed at https://complydoc.io/docs/guides/veil-mini/\n"
        ),
        after=(
            "Names and organisations are now read with it. It needs the "
            '[bold]multilingual-names[/] extra: pip install "complydoc\\[multilingual-names]".'
        ),
        onnx_after=(
            "Names and organisations are now read with it on CPU without PyTorch. It needs the "
            '[bold]onnx[/] extra: pip install "complydoc\\[onnx]".'
        ),
    ),
    "veil-nano": ModelSpec(
        name="veil-nano",
        title="Veil 1 Nano, a smaller Veil 1 Mini for the Latin alphabet (people, organisations)",
        url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-1-nano-onnx-0.1.0/veil-1-nano-v0.1-onnx.tar.gz"
        ),
        sha256="605d7201efa330aa695f64346fa19d6bc64a678c4b38658e9981208880c767a7",
        size_mb=102,
        licence="Apache-2.0",
        folder="veil-1-nano-v0.1-onnx",
        onnx_url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-1-nano-onnx-0.1.0/veil-1-nano-v0.1-onnx.tar.gz"
        ),
        onnx_sha256="605d7201efa330aa695f64346fa19d6bc64a678c4b38658e9981208880c767a7",
        onnx_size_mb=102,
        onnx_folder="veil-1-nano-v0.1-onnx",
        notice=(
            "Veil 1 Nano. Copyright 2026 Duarte Cardoso. Apache License 2.0\n"
            "(https://www.apache.org/licenses/LICENSE-2.0).\n\n"
            "Trained from Veil 1 Mini (Apache License 2.0), which is fine-tuned from\n"
            "microsoft/mdeberta-v3-base (MIT, Microsoft Corporation).\n\n"
            "Reads the Latin alphabet only: not Greek, Cyrillic, Arabic or Chinese text.\n\n"
            "Trained on openly licensed and synthetic documents; the sources and their licences\n"
            "are listed at https://complydoc.io/docs/guides/veil-mini/\n"
        ),
        after=(
            "Names and organisations are now read with it, unless Veil 1 Mini is installed. "
            "It reads the Latin alphabet only, on CPU without PyTorch. It needs the "
            '[bold]onnx[/] extra: pip install "complydoc\\[onnx]".'
        ),
        onnx_after=(
            "Names and organisations are now read with it, unless Veil 1 Mini is installed. "
            "It reads the Latin alphabet only, on CPU without PyTorch. It needs the "
            '[bold]onnx[/] extra: pip install "complydoc\\[onnx]".'
        ),
    ),
    "veil-instructions-mini": ModelSpec(
        name="veil-instructions-mini",
        title="Veil Instructions Mini, for text written as instructions to an AI model",
        url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-instructions-mini-0.2.0/veil-instructions-mini-v0.2.0.tar.gz"
        ),
        sha256="272fa304f4cb11512057caf7105b6e2e43c7be4866e430f391b6e86f5bd9ceb6",
        size_mb=519,
        licence="Apache-2.0",
        folder="veil-instructions-mini-v0.2",
        onnx_url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-instructions-mini-onnx-0.2.0/veil-instructions-mini-v0.2-onnx.tar.gz"
        ),
        onnx_sha256="656fe17e32c18560710f3126055da20e90257481e63614e098319675941e97f7",
        onnx_size_mb=349,
        onnx_folder="veil-instructions-mini-v0.2-onnx",
        notice=_INSTRUCTIONS_NOTICE,
        after=(
            "Hidden passages and text written as instructions to a model are now also read "
            "with it, by cd.load and every other check. It needs the "
            '[bold]multilingual-names[/] extra: pip install "complydoc\\[multilingual-names]".'
        ),
        onnx_after=(
            "Hidden passages and text written as instructions to a model are now also read "
            "with it on CPU without PyTorch, by cd.load and every other check. It needs the "
            '[bold]onnx[/] extra: pip install "complydoc\\[onnx]".'
        ),
    ),
    "veil-instructions-nano": ModelSpec(
        name="veil-instructions-nano",
        title="Veil Instructions Nano (Preview), 4-layer ONNX model for prompt instructions",
        url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-instructions-nano-onnx-0.1.0/veil-instructions-nano-v0.1-onnx.tar.gz"
        ),
        sha256="c332e803d4b42fb557d9b66b57ced9c07a9e2dacb475e3bb5b29b2226afb3837",
        size_mb=93,
        licence="Apache-2.0",
        folder="veil-instructions-nano-v0.1-onnx",
        onnx_url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-instructions-nano-onnx-0.1.0/veil-instructions-nano-v0.1-onnx.tar.gz"
        ),
        onnx_sha256="c332e803d4b42fb557d9b66b57ced9c07a9e2dacb475e3bb5b29b2226afb3837",
        onnx_size_mb=93,
        onnx_folder="veil-instructions-nano-v0.1-onnx",
        notice=_INSTRUCTIONS_NOTICE,
        after=(
            "Veil Instructions Nano (Preview) is installed on CPU without PyTorch. It needs the "
            '[bold]onnx[/] extra: pip install "complydoc\\[onnx]".'
        ),
        onnx_after=(
            "Veil Instructions Nano (Preview) is installed on CPU without PyTorch. It needs the "
            '[bold]onnx[/] extra: pip install "complydoc\\[onnx]".'
        ),
    ),
}


def home() -> Path:
    """Where downloaded models live: `$COMPLYDOC_HOME/models`, else the user's cache folder."""
    base = os.environ.get("COMPLYDOC_HOME")
    if base:
        return Path(base).expanduser() / "models"
    cache = os.environ.get("XDG_CACHE_HOME")
    root = Path(cache).expanduser() if cache else Path.home() / ".cache"
    return root / "complydoc" / "models"


def installed_path(name: str) -> Path | None:
    """The folder of a downloaded model, or None when it is not on this machine."""
    spec = MODELS.get(name)
    if spec is None:
        return None
    folder = home() / spec.name
    return folder if (folder / "config.json").is_file() else None


def resolve(name: str) -> str:
    """A model's folder when `name` is one of ours and downloaded; `name` otherwise."""
    path = installed_path(name)
    return str(path) if path is not None else name


def install(
    name: str,
    *,
    force: bool = False,
    onnx: bool = False,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Download, verify and unpack a model; return its folder.

    With `onnx=True` the INT8 ONNX build is fetched instead of the PyTorch one. It goes
    to the same folder, so everything that reads the model finds it by the same name,
    and it runs on CPU without PyTorch.

    Raises KeyError for a name that is not offered, ValueError when the download does
    not match its checksum (nothing is kept), and OSError when it cannot be fetched.
    """
    spec = MODELS[name]
    if onnx and not spec.onnx_url:
        raise ValueError(f"{name} has no ONNX build")
    want_onnx = onnx or (bool(spec.onnx_url) and spec.url == spec.onnx_url)
    url, sha256, folder = (
        (spec.onnx_url, spec.onnx_sha256, spec.onnx_folder)
        if want_onnx
        else (spec.url, spec.sha256, spec.folder)
    )
    target = home() / spec.name
    if (
        not force
        and installed_path(name) is not None
        and (target / "model.onnx").is_file() == want_onnx
    ):
        return target
    home().mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home(), prefix=f".{spec.name}-") as scratch:
        archive = Path(scratch) / "model.tar.gz"
        digest = hashlib.sha256()
        # The scheme is fixed above; nothing here takes a URL from the caller.
        with urllib.request.urlopen(url, timeout=60) as reply, archive.open("wb") as out:  # noqa: S310
            total = int(reply.headers.get("Content-Length") or 0)
            done = 0
            while chunk := reply.read(1 << 20):
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        if digest.hexdigest() != sha256:
            raise ValueError(
                f"the download of {name} does not match its checksum; nothing was installed"
            )
        unpacked = Path(scratch) / "unpacked"
        with tarfile.open(archive) as tar:
            tar.extractall(unpacked, filter="data")
        source = unpacked / folder
        if not (source / "config.json").is_file():
            raise ValueError(f"the archive of {name} does not hold a model")
        if spec.notice:
            (source / "NOTICE").write_text(spec.notice, encoding="utf-8")
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(source), target)
    return target
