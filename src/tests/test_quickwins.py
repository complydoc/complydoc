"""What to do next, and what it would buy.

The audit says what is wrong; this says what to do. Two rules keep it from
becoming a nag, and both are what these tests check: it never predicts a score
it cannot know, and it always says who has to act.
"""

from __future__ import annotations

import pytest

from complydoc.audit.run import run_audit
from complydoc.report.quickwins import quick_wins
from tests.helpers import FIXTURES, requires_ocr

ALL = ("cost", "readiness", "sensitive")


@pytest.fixture(scope="module")
def report(config):
    return run_audit(FIXTURES, config, ALL, ocr=False)


def test_every_win_names_the_documents_it_applies_to(report):
    """Every quick win lists its documents."""
    found = quick_wins(report)
    assert found
    assert all(w.documents for w in found)
    assert all(w.affected == len(w.documents) for w in found)


def test_every_win_says_who_has_to_do_it(report):
    """Every quick win states who acts."""
    assert all(w.actor in {"complydoc", "you"} for w in quick_wins(report))


def test_the_biggest_win_comes_first(report):
    found = quick_wins(report)
    assert [w.affected for w in found] == sorted((w.affected for w in found), reverse=True)


def test_pages_nothing_came_off_are_offered_to_ocr(report):
    """The one the tool can act on itself, and the one that moves the bill."""
    found = {w.id: w for w in quick_wins(report)}
    entry = found.get("ocr_blank_pages")
    assert entry is not None, "the fixtures include scans"
    assert entry.actor == "complydoc"
    assert entry.saving_usd_per_1000 is not None


@requires_ocr
def test_running_ocr_removes_the_reason_to_run_ocr(config):
    """A quick win that has already been taken should stop being offered."""
    assert "ocr_blank_pages" not in {
        w.id for w in quick_wins(run_audit(FIXTURES, config, ALL, ocr=True))
    }


def test_a_win_never_predicts_a_score(report):
    """Quick win text contains no predicted score."""
    for win in quick_wins(report):
        assert "/100" not in (win.effect or "")
        assert "/100" not in win.detail


def test_an_unsupported_file_is_not_called_broken(report):
    """A folder holding a text file is normal; a truncated PDF is not."""
    found = {w.id: w for w in quick_wins(report)}
    assert not set(found["unsupported_types"].documents) & set(found["unreadable_files"].documents)


def test_the_saving_matches_the_price_the_report_shows(report):
    """The quoted saving matches the cost page."""
    from complydoc.cost.comparison import build_comparison, headline_comparison

    entry = next(w for w in quick_wins(report) if w.id == "ocr_blank_pages")
    headline = headline_comparison(build_comparison(report), "claude-sonnet-5")
    spread = headline.by_key("vision").per_1000_usd - headline.by_key("text_ocr").per_1000_usd
    share = entry.affected / len(report.documents)
    assert entry.saving_usd_per_1000 == round(spread * share, 4)
