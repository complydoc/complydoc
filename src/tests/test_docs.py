"""The documentation, checked the way code is checked.

Two things rot in documentation: the examples stop working, and the reference
drifts from what the tool does. Both are checked here.

Every example in a guide is a real file under `docs/examples`, included into the
page and executed below, so a guide that stops working fails the build. The
reference pages are generated at build time, so the test checks the build still
produces them.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
EXAMPLES = sorted((DOCS / "examples").glob("*.py"))
SERVERS = {"litellm_guardrail", "open_webui"}
"""Examples that answer requests until stopped, run in test_docs_servers.py."""


def test_there_are_examples_to_check():
    assert EXAMPLES, "the guides include these; an empty folder means they stopped being real"


@pytest.mark.parametrize(
    "example", [e for e in EXAMPLES if e.stem not in SERVERS], ids=lambda p: p.stem
)
def test_every_example_in_the_guides_runs(example: Path, tmp_path: Path):
    """Run from the root of a checkout."""
    import importlib.util

    source = example.read_text(encoding="utf-8")
    required = [
        name.strip()
        for line in source.splitlines()
        if line.startswith("# requires:")
        for name in line.removeprefix("# requires:").split(",")
    ]
    if "langchain_community" in source:
        required.append("langchain_community")
    missing = [name for name in required if importlib.util.find_spec(name) is None]
    if missing:
        pytest.skip(f"needs {', '.join(missing)}")
    result = subprocess.run(
        [sys.executable, str(example)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT / "src")},
    )
    assert result.returncode == 0, f"{example.name} failed:\n{result.stderr[-2000:]}"
    assert result.stdout.strip(), f"{example.name} printed nothing, so it shows nothing"


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_every_example_is_shown_on_a_page(example: Path):
    """Every example is included in a documentation page."""
    needle = f'--8<-- "examples/{example.name}"'
    pages = list((DOCS / "guides").rglob("*.md")) + list((DOCS / "explanation").rglob("*.md"))
    assert any(needle in page.read_text(encoding="utf-8") for page in pages), needle


def test_the_site_content_builds_with_every_reference_page(tmp_path: Path):
    """The reference is generated, so building it is the only way to check it."""
    pytest.importorskip("griffe", reason="the docs group is not installed")
    sys.path.insert(0, str(ROOT / "src" / "scripts"))
    try:
        import build_docs
    finally:
        sys.path.remove(str(ROOT / "src" / "scripts"))

    out = tmp_path / "docs"
    # The schema files and the text for assistants are the site's; here, in the temporary folder.
    build_docs.SCHEMAS = tmp_path / "schema"
    build_docs.LLMS = tmp_path / "llms"
    assert build_docs.build(out) > 20
    assert (tmp_path / "schema" / "report.json").is_file()
    for page in ("cli", "api", "report", "configuration", "identifiers"):
        assert (out / "reference" / f"{page}.md").exists(), page

    # Generated from the Typer app, so every command has to appear.
    from complydoc.cli import app

    rendered = (out / "reference" / "cli.md").read_text(encoding="utf-8")
    for command in app.registered_commands:
        name = command.name or (command.callback.__name__ if command.callback else "")
        assert f"complydoc {name.replace('_', '-')}" in rendered, name

    # Nothing is left for the site to show as written, and every link finds its page.
    pages = {p.relative_to(out).with_suffix("").as_posix() for p in out.rglob("*.md*")}
    for page in out.rglob("*.md*"):
        text = page.read_text(encoding="utf-8")
        assert "--8<--" not in text and "\n!!! " not in text, page
        assert not re.search(r"\]\((?!https?:)[^)]*\.md[)#]", text), page
        for target in re.findall(r"\]\(/docs/([^)#]*)", text):
            slug = target.strip("/") or "index"
            if slug.startswith("schema/"):
                # The report's JSON Schemas are served as files, not as pages.
                served = slug.split("/", 1)[1]
                assert (tmp_path / "schema" / served).is_file(), (
                    f"{page.relative_to(out)} links to {target}"
                )
                continue
            assert slug in pages, f"{page.relative_to(out)} links to {target}"

        # "Edit page" opens the file in docs/; a generated page has none, so no link.
        edit = re.search(r"^editUrl: (.+)$", text, re.M)
        assert edit, page
        relative = page.relative_to(out)
        if (DOCS / relative).is_file():
            assert edit.group(1).endswith(f"/edit/development/docs/{relative.as_posix()}"), page
        else:
            assert edit.group(1) == "false", page

    # llms.txt lists every page but the home page, and llms-full.txt holds the text of each.
    index = (tmp_path / "llms" / "llms.txt").read_text(encoding="utf-8")
    full = (tmp_path / "llms" / "llms-full.txt").read_text(encoding="utf-8")
    listed = re.findall(r"^- \[[^\]]+\]\(https://complydoc\.io/docs/([^)]+)/\)", index, re.M)
    assert sorted(listed) == sorted(pages - {"index"})
    for slug in listed:
        assert f"\nSource: https://complydoc.io/docs/{slug}/\n" in full, slug
    assert "](/docs/" not in index + full


def test_the_documented_schema_version_is_the_real_one():
    """It said 10 while the schema was at 12, because nothing checked it."""
    from complydoc.report.models import SCHEMA_VERSION

    index = (DOCS / "index.mdx").read_text(encoding="utf-8")
    assert f"`schema_version`, currently {SCHEMA_VERSION}." in index, (
        f"docs/index.mdx names a schema version that is not {SCHEMA_VERSION}"
    )
