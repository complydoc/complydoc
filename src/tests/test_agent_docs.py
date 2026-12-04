"""Prose that tells a reader or an agent what exists is checked against what does.

These replace sentences that used to sit in CONTRIBUTING.md and the shipped skill and went
stale without anyone noticing: a command renamed, a sample refreshed in one place only.
"""

from __future__ import annotations

import hashlib
import re
from importlib.resources import files
from pathlib import Path

import typer.main

from complydoc.cli import app
from tests.helpers import FIXTURES

SKILL = Path(str(files("complydoc.skill").joinpath("SKILL.md")))
SAMPLES = Path(__file__).resolve().parents[1] / "complydoc" / "sample"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_every_sample_document_is_a_copy_of_a_fixture():
    """The samples are copies made by `make sample`; a fixture edited alone leaves a stale demo."""
    fixtures = {_digest(path) for path in FIXTURES.iterdir() if path.is_file()}
    stale = [path.name for path in sorted(SAMPLES.iterdir()) if _digest(path) not in fixtures]
    assert not stale, f"not byte-identical to any fixture, run `make sample`: {stale}"


def _commands_in_the_skill() -> list[str]:
    """The `complydoc <command>` names in the skill's command table."""
    table = SKILL.read_text(encoding="utf-8").split("| Command | Scope |", 1)[1]
    return re.findall(r"^\| `complydoc (\w[\w-]*)", table, flags=re.MULTILINE)


def test_every_command_the_skill_lists_exists():
    names = {command.name or command.callback.__name__ for command in app.registered_commands}
    names |= {group.name for group in app.registered_groups}
    listed = _commands_in_the_skill()
    assert len(listed) >= 10, "the skill's command table was not found"
    assert not set(listed) - names, f"the skill lists commands the CLI lacks: {set(listed) - names}"


def test_every_flag_the_skill_names_exists_on_some_command():
    flags = {
        option
        for command in typer.main.get_command(app).commands.values()
        for param in getattr(command, "params", [])
        for option in [*getattr(param, "opts", []), *getattr(param, "secondary_opts", [])]
    }
    text = SKILL.read_text(encoding="utf-8")
    named = set(re.findall(r"`(--[a-z][a-z-]+)", text))
    assert not named - flags, f"the skill names flags no command accepts: {sorted(named - flags)}"
