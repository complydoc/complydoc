"""The branch and commit hygiene rules that used to be prose in the unslop skill."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "unslop.py"
spec = importlib.util.spec_from_file_location("unslop", SCRIPT)
assert spec and spec.loader
unslop = importlib.util.module_from_spec(spec)
sys.modules["unslop"] = unslop
spec.loader.exec_module(unslop)


@pytest.mark.parametrize(
    "name",
    [
        "feature/34-uk-nhs-number",
        "chore/trim-duplicates",
        "docs/versioning-policy",
        "prices/2026-12-01",
    ],
)
def test_a_conventional_branch_name_passes(name):
    assert unslop.check_branch(name) == []


@pytest.mark.parametrize("name", ["main", "development", "HEAD"])
def test_long_lived_branches_are_left_alone(name):
    assert unslop.check_branch(name) == []


@pytest.mark.parametrize(
    "name", ["claude/project-thread-2q9zre", "my-branch", "Feature/Foo", "wip"]
)
def test_other_names_are_flagged(name):
    assert [finding.rule for finding in unslop.check_branch(name)]


def test_assistant_attribution_is_flagged_in_a_line():
    line = "Co-Authored-By: Claude <noreply@anthropic.com>"  # unslop: ok
    assert unslop.check_line("README.md", line)


def test_a_waived_line_is_not_flagged():
    assert unslop.check_line("src/complydoc/x.py", "print('out')  # unslop: ok") == []


def test_missing_newline_marker_does_not_increment_the_new_line_number():
    diff = "+++ b/sample.py\n@@ -1 +1 @@\n-old\n\\ No newline at end of file\n+new\n"
    assert unslop.added_lines(diff) == [("sample.py", 1, "new")]
