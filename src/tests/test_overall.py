"""Global readiness: content, cost and exposure in one number.

An unmeasured factor is dropped and the remaining weights renormalised, and the
result states which factors it used.
"""

from __future__ import annotations

import pytest

from complydoc.audit.run import run_audit
from complydoc.readiness.scoring import band_label
from complydoc.report.overall import overall_readiness
from tests.helpers import FIXTURES

ALL = ("cost", "readiness", "sensitive")


@pytest.fixture(scope="module")
def report(config):
    return run_audit(FIXTURES, config, ALL, ocr=False)


@pytest.fixture(scope="module")
def score(report, config):
    return overall_readiness(report, config.readiness.overall)


def test_a_full_run_measures_every_factor(score):
    result = score
    assert not result.partial
    assert [f.key for f in result.factors] == ["content", "cost", "exposure"]
    assert all(f.score is not None for f in result.factors)


def test_a_factor_nobody_measured_is_dropped_not_scored_nought(score, config):
    """`complydoc readiness` runs no cost estimate and no scan.

    Those factors are left out of the score.
    """
    partial = overall_readiness(
        run_audit(FIXTURES, config, ("readiness",), ocr=False), config.readiness.overall
    )
    full = score

    assert partial.partial
    assert [f.key for f in partial.factors if not f.measured] == ["cost", "exposure"]
    assert partial.score is not None
    content = next(f for f in partial.factors if f.key == "content")
    assert partial.score == content.score, "one factor left, so the score equals it"
    assert partial.score != full.score


def test_the_bands_count_documents_not_the_average(score):
    """The mean is one number and it hides the tail."""
    result = score
    assert sum(result.bands.values()) == result.scored_documents
    assert set(result.bands) <= {"ready", "workable", "needs work", "not ready"}


def test_the_score_reads_the_same_way_round_as_the_content_score():
    assert band_label(90) == "ready"
    assert band_label(60) == "workable"
    assert band_label(30) == "needs work"
    assert band_label(10) == "not ready"


def test_a_document_full_of_confirmed_identifiers_scores_below_a_clean_one(score):
    result = score
    exposure = next(f for f in result.factors if f.key == "exposure")
    assert exposure.score is not None
    assert exposure.score < 100, "the fixtures carry identifiers"


def test_a_scanned_folder_scores_worse_on_cost_than_a_native_one(score):
    """A page nothing can be read off has to be sent to a model as an image."""
    without = score
    cost = next(f for f in without.factors if f.key == "cost")
    assert cost.score is not None
    assert cost.score < 100, "some fixtures are scans with OCR off"


def test_the_weights_are_visible(score):
    """A score whose weights are not shown is what this tool refuses to emit."""
    result = score
    assert all(f.weight > 0 for f in result.factors)
    assert all(f.why for f in result.factors)


def test_turning_it_off_produces_no_score(report):
    from complydoc.config.schema import OverallConfig

    result = overall_readiness(report, OverallConfig(enabled=False))
    assert result.score is None
    assert not result.bands
