"""Fetching the name model for the MCP server, once, outside the network guard.

A scan never downloads anything: it runs inside the guard, and a model missing from disk
is reported as a category that could not be scanned. The edition of the extension that
masks names asks for the model once instead, when the server starts: it is fetched by a
process of its own, so the guard of this one never lets a connection through, and the
server answers from the first message while the download runs.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys

NAME_MODEL = "veil-mini"
"""The model `config/sensitive.yaml` reads names with when it is downloaded."""

_FETCH = f"from complydoc.sensitive.downloads import install\ninstall({NAME_MODEL!r})\n"


def can_read_names() -> bool:
    """Whether the libraries the name model needs are installed at all."""
    return importlib.util.find_spec("transformers") is not None


def name_model_on_disk() -> bool:
    from complydoc.sensitive.downloads import installed_path

    return installed_path(NAME_MODEL) is not None


def fetch_name_model() -> subprocess.Popen[bytes] | None:
    """Start fetching the name model in a process of its own, or None when there is
    nothing to fetch: it is already on disk, or the libraries to read it are not installed."""
    if not can_read_names() or name_model_on_disk():
        return None
    # Its output goes nowhere near stdout, which carries the protocol.
    return subprocess.Popen(
        [sys.executable, "-c", _FETCH],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=sys.stderr,
    )
