"""Report discovery and sidecar file resolution for the local viewer server."""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = [
    "API",
    "FoundReport",
    "concepts_file_for",
    "file_for",
    "find_reports",
    "ignore_file_for",
]

API = "api"

_KEPT = ("ignores", "concepts", "categories", "evals")
"""The files beside the documents that the viewer may read and change."""


@dataclass(frozen=True)
class FoundReport:
    """A report JSON file found in a folder."""

    id: str
    """Stable for a path, so a reloaded page asks for the same report."""
    path: Path
    name: str
    """The path the viewer shows: relative to the folder it was found in."""
    size: int
    modified: float
    schema_version: int | None
    target: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "size": self.size,
            "modified": self.modified,
            "schema_version": self.schema_version,
            "target": self.target,
            "url": f"{API}/reports/{self.id}",
        }


@dataclass(frozen=True)
class _Known:
    """What the server needs of a report, read from it once per version of the file."""

    schema_version: int | None
    target: str
    read: dict[str, str | None]
    """The ignore and concepts files the run read, by kind, where it read one."""


_cache: dict[tuple[Path, int, float], _Known | None] = {}
_cache_lock = threading.Lock()
_parse_lock = threading.Lock()
"""One report parsed at a time: a large one takes gigabytes while it is, and the viewer's
first requests arrive together."""


def _known(path: Path, size: int, modified: float) -> _Known | None:
    """What the server needs of a report, or None when the file is not one.

    A folder of reports also holds routing manifests, diffs and chunk reports.
    Only an audit report has a `run` with a schema version and a list of
    documents, so that is what is looked for. The answer is kept per file
    version, so a report is parsed once, not on every request.
    """
    key = (path, size, modified)
    with _cache_lock:
        if key in _cache:
            return _cache[key]
    with _parse_lock:
        with _cache_lock:
            if key in _cache:
                return _cache[key]
        result: _Known | None = None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            data = None
        if isinstance(data, dict):
            run = data.get("run")
            if (
                isinstance(run, dict)
                and "schema_version" in run
                and isinstance(data.get("documents"), list)
            ):
                version = run.get("schema_version")
                read = {
                    kind: file
                    if isinstance(file := (data.get(kind) or {}).get("file"), str)
                    else None
                    for kind in _KEPT
                }
                result = _Known(
                    version if isinstance(version, int) else None,
                    str(run.get("target") or ""),
                    read,
                )
        del data
        with _cache_lock:
            _cache[key] = result
    return result


def _identify(path: Path, size: int, modified: float) -> tuple[int | None, str] | None:
    """The schema version and audited folder of a report, or None when it is not one."""
    known = _known(path, size, modified)
    return None if known is None else (known.schema_version, known.target)


def _report_id(path: Path) -> str:
    return hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:16]


def find_reports(*sources: str | Path) -> list[FoundReport]:
    """Every audit report in `sources`, each a report file or a folder searched below.

    Newest first. A file that is not an audit report, such as a routing manifest,
    is left out.
    """
    found: dict[Path, FoundReport] = {}
    for source in sources or (Path(".complydoc"),):
        root = Path(source).expanduser().resolve()
        if root.is_file():
            candidates = [(root, root.parent)]
        elif root.is_dir():
            # A report's `.parts` folder holds what is kept out of it, never a report.
            candidates = [
                (path, root)
                for path in sorted(root.rglob("*.json"))
                if not any(part.endswith(".parts") for part in path.relative_to(root).parts[:-1])
            ]
        else:
            continue
        for path, base in candidates:
            if path in found:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            identified = _identify(path, stat.st_size, stat.st_mtime)
            if identified is None:
                continue
            schema_version, target = identified
            found[path] = FoundReport(
                id=_report_id(path),
                path=path,
                name=path.relative_to(base).as_posix(),
                size=stat.st_size,
                modified=stat.st_mtime,
                schema_version=schema_version,
                target=target,
            )
    return sorted(found.values(), key=lambda report: report.modified, reverse=True)


def file_for(report_path: Path, kind: str) -> Path | None:
    """The file of this `kind` (`ignores`, `concepts`, `categories` or `evals`) that a report's
    folder keeps, or None.

    The one the run read, when it is still there and still valid, else the file
    of that kind at the top of the folder the report audited. None when that
    folder is not on this machine.
    """
    from complydoc.categories import CATEGORIES_FILENAME, CategoryError, load_categories
    from complydoc.concepts import CONCEPTS_FILENAME, ConceptError, load_concepts
    from complydoc.evals import EVALS_FILENAME, EvalError, load_evals
    from complydoc.ignores import IGNORE_FILENAME, IgnoreError, load_ignores

    filename, load, error = {
        "evals": (EVALS_FILENAME, load_evals, EvalError),
        "ignores": (IGNORE_FILENAME, load_ignores, IgnoreError),
        "concepts": (CONCEPTS_FILENAME, load_concepts, ConceptError),
        "categories": (CATEGORIES_FILENAME, load_categories, CategoryError),
    }[kind]
    try:
        stat = report_path.stat()
    except OSError:
        return None
    known = _known(report_path, stat.st_size, stat.st_mtime)
    if known is None:
        return None
    read = known.read.get(kind)
    if isinstance(read, str) and read.endswith((".yaml", ".yml")) and Path(read).is_file():
        try:
            load(Path(read))
            return Path(read)
        except error:
            pass
    target = Path(known.target)
    if not target.is_absolute():
        return None
    folder = target if target.is_dir() else target.parent
    return folder / filename if folder.is_dir() else None


def ignore_file_for(report_path: Path) -> Path | None:
    """The ignore file a finding in this report is set aside in, or None."""
    return file_for(report_path, "ignores")


def concepts_file_for(report_path: Path) -> Path | None:
    """The concepts file the folder this report audited keeps, or None."""
    return file_for(report_path, "concepts")
