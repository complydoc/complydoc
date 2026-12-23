"""The documents in complydoc/corpus, each read with `cd.load` and checked against its `case.yaml`.

The documents live in their own repository, so this one stays small. Without a checkout of it
the test is skipped:

    git clone https://github.com/complydoc/corpus ../corpus
    COMPLYDOC_CORPUS_DIR=../corpus uv run pytest src/tests/test_corpus.py -rxX

A case with `status: xfail` is a known problem. It may still pass, as some show only with an
optional model installed.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
import yaml

import complydoc as cd
from tests.helpers import requires_ocr

CORPUS_DIR = os.environ.get("COMPLYDOC_CORPUS_DIR")


def _cases() -> list[Any]:
    if not CORPUS_DIR:
        return []
    cases = Path(CORPUS_DIR).expanduser() / "cases"
    found = []
    for path in sorted(cases.glob("*/*/case.yaml")):
        case = yaml.safe_load(path.read_text(encoding="utf-8"))
        reason = case.get("issue") or "known problem, see case.yaml"
        marks = (
            [pytest.mark.xfail(reason=reason, strict=False)] if case["status"] == "xfail" else []
        )
        found.append(pytest.param(path.parent / case["file"], case, id=case["id"], marks=marks))
    # A wrong path would otherwise look the same as no path: everything skipped.
    if not found:
        raise FileNotFoundError(f"COMPLYDOC_CORPUS_DIR has no cases/*/*/case.yaml: {CORPUS_DIR}")
    return found


@pytest.mark.skipif(not CORPUS_DIR, reason="set COMPLYDOC_CORPUS_DIR to a complydoc/corpus clone")
@requires_ocr
@pytest.mark.parametrize(("document", "case"), _cases())
def test_a_corpus_document_reads_as_its_case_says(document: Path, case: dict[str, Any]) -> None:
    expect = dict(case.get("expect") or {})
    if not expect:
        pytest.skip("the case has no expect section")
    result = cd.load(document)

    if "verdict" in expect:
        assert result.verdict == expect.pop("verdict")
    if "min_chars" in expect:
        assert len(result.text) >= expect.pop("min_chars")
    if "min_removed" in expect:
        assert result.removed >= expect.pop("min_removed")
    if "max_removed" in expect:
        assert result.removed <= expect.pop("max_removed")
    if "instruction" in expect:
        assert result.instruction is expect.pop("instruction")
    if expect.pop("unread_none", False):
        assert result.unread is None
    for text in expect.pop("must_contain", []):
        assert text in result.text
    for text in expect.pop("must_not_contain", []):
        assert text not in result.text
    assert not expect, f"checks this test does not know: {sorted(expect)}"
