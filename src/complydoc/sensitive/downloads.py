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
    ),
    "veil-instructions-mini": ModelSpec(
        name="veil-instructions-mini",
        title="Veil Instructions Mini, for text written as instructions to an AI model",
        url=(
            "https://github.com/complydoc/complydoc/releases/download/"
            "models-veil-instructions-mini-0.1.0/veil-instructions-mini-v0.1.0.tar.gz"
        ),
        sha256="7c46d871b53eb7649d99ee50a634f2f0010eebefb519c61517b3fb7a97f9d167",
        size_mb=519,
        licence="Apache-2.0",
        folder="veil-instructions-mini-v0.1",
        notice=(
            "Veil Instructions Mini. Copyright 2026 Duarte Cardoso. Apache License 2.0\n"
            "(https://www.apache.org/licenses/LICENSE-2.0).\n\n"
            "Fine-tuned from microsoft/mdeberta-v3-base (MIT, Microsoft Corporation).\n"
            "https://complydoc.io/docs/guides/veil-instructions-mini/\n"
        ),
        after=(
            "Hidden passages and text written as instructions to a model are now also read "
            "with it, by cd.load and every other check. It needs the "
            '[bold]multilingual-names[/] extra: pip install "complydoc\\[multilingual-names]".'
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
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Download, verify and unpack a model; return its folder.

    Raises KeyError for a name that is not offered, ValueError when the download does
    not match its checksum (nothing is kept), and OSError when it cannot be fetched.
    """
    spec = MODELS[name]
    target = home() / spec.name
    if not force and installed_path(name) is not None:
        return target
    home().mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home(), prefix=f".{spec.name}-") as scratch:
        archive = Path(scratch) / "model.tar.gz"
        digest = hashlib.sha256()
        # The scheme is fixed above; nothing here takes a URL from the caller.
        with urllib.request.urlopen(spec.url, timeout=60) as reply, archive.open("wb") as out:  # noqa: S310
            total = int(reply.headers.get("Content-Length") or 0)
            done = 0
            while chunk := reply.read(1 << 20):
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        if digest.hexdigest() != spec.sha256:
            raise ValueError(
                f"the download of {name} does not match its checksum; nothing was installed"
            )
        unpacked = Path(scratch) / "unpacked"
        with tarfile.open(archive) as tar:
            tar.extractall(unpacked, filter="data")
        source = unpacked / spec.folder
        if not (source / "config.json").is_file():
            raise ValueError(f"the archive of {name} does not hold a model")
        (source / "NOTICE").write_text(spec.notice, encoding="utf-8")
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(source), target)
    return target
