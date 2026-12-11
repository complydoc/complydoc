"""Tests for Office zip-bomb guards and lazy top-level package imports."""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from complydoc.ingest.base import IngestOptions, LoaderError, check_zip_archive
from complydoc.ingest.docx import DocxLoader
from complydoc.ingest.pptx import PptxLoader
from complydoc.ingest.xlsx import XlsxLoader


def _make_zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return path


def test_check_zip_archive_rejects_oversized_part(tmp_path: Path):
    archive = _make_zip(tmp_path / "big.docx", {"word/document.xml": b"a" * 4096})
    with pytest.raises(LoaderError, match="part limit"):
        check_zip_archive(archive, max_part_bytes=1024)


def test_check_zip_archive_rejects_oversized_total(tmp_path: Path):
    archive = _make_zip(
        tmp_path / "total.xlsx",
        {"a.xml": b"a" * 800, "b.xml": b"b" * 800, "c.xml": b"c" * 800},
    )
    with pytest.raises(LoaderError, match="total limit"):
        check_zip_archive(archive, max_part_bytes=1024, max_total_bytes=2000)


def test_check_zip_archive_rejects_too_many_entries(tmp_path: Path):
    archive = _make_zip(
        tmp_path / "many.pptx",
        {f"p{i}.xml": b"x" for i in range(12)},
    )
    with pytest.raises(LoaderError, match="entries"):
        check_zip_archive(archive, max_entries=10)


@pytest.mark.parametrize(
    ("loader", "suffix"),
    [(DocxLoader(), ".docx"), (XlsxLoader(), ".xlsx"), (PptxLoader(), ".pptx")],
)
def test_office_loaders_enforce_zip_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, loader: object, suffix: str
):
    archive = _make_zip(tmp_path / f"bomb{suffix}", {"entry.xml": b"0" * 2048})
    monkeypatch.setattr("complydoc.ingest.base.MAX_ZIP_PART_BYTES", 512)
    with pytest.raises(LoaderError):
        loader.load(archive, IngestOptions())  # type: ignore[attr-defined]


def test_importing_complydoc_defers_heavy_api_module():
    code = (
        "import sys, complydoc; "
        "assert 'complydoc.api' not in sys.modules; "
        "assert complydoc.__version__; "
        "assert callable(complydoc.security_audit); "
        "assert 'complydoc.api' in sys.modules"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
