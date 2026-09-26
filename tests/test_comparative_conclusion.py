"""Regression tests for unique-leader versus tied-lead interpretation."""

import pytest

from pt.bayesian import run_bayesian_policy_analysis, run_bayesian_update
from pt.comparative_conclusion import comparative_conclusion
from pt.schemas import TestingResult


def test_equal_support_retains_the_complete_tie_set() -> None:
    result = run_bayesian_update(TestingResult(evidence_likelihoods=[]), ["h2", "h1", "h3"])

    conclusion = comparative_conclusion(result)

    assert conclusion.status == "indeterminate_tie"
    assert conclusion.leading_hypothesis_ids == ["h2", "h1", "h3"]
    assert conclusion.maximum_comparative_support == pytest.approx(1 / 3, abs=1e-6)
    assert result.prior_sensitivity is None


def test_unequal_support_has_one_leader() -> None:
    result = run_bayesian_update(
        TestingResult(evidence_likelihoods=[]),
        ["h1", "h2"],
        priors={"h1": 0.75, "h2": 0.25},
    )

    conclusion = comparative_conclusion(result)

    assert conclusion.status == "unique_leader"
    assert conclusion.leading_hypothesis_ids == ["h1"]
    assert conclusion.maximum_comparative_support == 0.75


def test_policy_scenarios_do_not_publish_first_tied_item_as_top() -> None:
    result = run_bayesian_policy_analysis(
        TestingResult(evidence_likelihoods=[]),
        ["h1", "h2"],
        include_residual=False,
    )

    assert result.policy_sensitivity is not None
    assert all(
        scenario.top_hypothesis_id is None
        for scenario in result.policy_sensitivity.scenarios
    )
