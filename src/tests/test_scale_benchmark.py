"""The scale benchmark: the same folder for a seed, and a result two runs can be compared by."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import complydoc as cd

BENCHMARK = Path(__file__).resolve().parents[2] / "examples" / "scale-benchmark"


@pytest.fixture(scope="module")
def corpus():
    sys.path.insert(0, str(BENCHMARK))
    try:
        import make_corpus
    finally:
        sys.path.remove(str(BENCHMARK))
    return make_corpus


def test_a_seed_gives_the_same_bytes_every_time(corpus, tmp_path):
    first = corpus.make_corpus(tmp_path / "a", 8, seed=3)
    assert corpus.make_corpus(tmp_path / "b", 8, seed=3) == first
    assert corpus.make_corpus(tmp_path / "c", 8, seed=4)["sha256"] != first["sha256"]


def test_a_larger_folder_starts_with_the_smaller_one(corpus, tmp_path):
    corpus.make_corpus(tmp_path / "small", 4, seed=0)
    corpus.make_corpus(tmp_path / "large", 8, seed=0)
    for path in (tmp_path / "small").iterdir():
        assert (tmp_path / "large" / path.name).read_bytes() == path.read_bytes()


def test_a_folder_with_files_in_it_is_refused(corpus, tmp_path):
    (tmp_path / "mine.txt").write_text("keep")
    with pytest.raises(FileExistsError):
        corpus.make_corpus(tmp_path, 1, seed=0)


def test_each_kind_holds_what_its_name_says(corpus, tmp_path):
    corpus.make_corpus(tmp_path, 4, seed=0)
    gateway = cd.Gateway(engine="none")
    read = {p.stem.split("-")[1]: cd.load(p, gateway=gateway) for p in tmp_path.iterdir()}
    assert set(read) == set(corpus.KINDS)
    assert read["text"].verdict == "ready"
    assert read["hidden"].instruction
    for kind in ("identifiers", "docx"):
        assert "Contact" in read[kind].text
        assert corpus.CARD not in read[kind].text


def test_only_the_result_is_printed_to_standard_output():
    result = subprocess.run(
        [sys.executable, str(BENCHMARK / "run.py"), "--documents", "4", "--jobs", "1"],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    measured = json.loads(result.stdout)
    assert measured["corpus"]["documents"] == 4
    assert measured["jobs"] == 1
    for field in ("seconds", "documents_per_second", "peak_memory_mb", "report_mb"):
        assert measured[field] > 0, field
    assert measured["environment"]["complydoc"] == cd.__version__
