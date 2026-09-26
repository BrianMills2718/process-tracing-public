"""Tests for deterministic synthesis verdict calibration."""

from __future__ import annotations

from pt.schemas import (
    BayesianResult,
    EvidenceCluster,
    EvidenceLikelihood,
    EvidencePredictionLink,
    HypothesisPosterior,
    HypothesisLikelihood,
    HypothesisVerdict,
    PartitionAudit,
    PredictionContrast,
    RivalPairAudit,
    SynthesisResult,
    TestingResult,
)
from pt.diagnostic_strength import favorable_diagnostic_strength_stats
from pt.verdict_calibration import calibrate_synthesis_verdicts


def _synthesis(status: str) -> SynthesisResult:
    return SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h_low",
                status=status,
                key_evidence_for=[],
                key_evidence_against=[],
                reasoning="The model overstated this verdict.",
                steelman="A fair reader could still see a weak possible case.",
                posterior_robustness="moderate",
            )
        ],
        comparative_analysis="comparison",
        analytical_narrative="narrative",
        limitations=[],
        suggested_further_tests=[],
    )


def _bayesian(final_posterior: float, prior: float = 0.20) -> BayesianResult:
    return BayesianResult(
        posteriors=[
            HypothesisPosterior(
                hypothesis_id="h_low",
                prior=prior,
                updates=[],
                final_posterior=final_posterior,
                robustness="moderate",
            )
        ],
        ranking=["h_low"],
    )


def _two_hypothesis_bayesian(
    target_posterior: float = 0.60,
    target_prior: float = 0.50,
) -> BayesianResult:
    return BayesianResult(
        posteriors=[
            HypothesisPosterior(
                hypothesis_id="h_low",
                prior=target_prior,
                updates=[],
                final_posterior=target_posterior,
                robustness="moderate",
            ),
            HypothesisPosterior(
                hypothesis_id="h_rival",
                prior=1.0 - target_prior,
                updates=[],
                final_posterior=1.0 - target_posterior,
                robustness="moderate",
            ),
        ],
        ranking=["h_low", "h_rival"],
    )


def _partition_audit(h1: str = "h_low", h2: str = "h_rival") -> PartitionAudit:
    return PartitionAudit(
        research_question_adequate=True,
        rival_pairs=[
            RivalPairAudit(
                h1_id=h1,
                h2_id=h2,
                overlap_concern=False,
                complementary_concern=False,
                absorptive_concern=False,
                prediction_contrasts=[
                    PredictionContrast(
                        h1_prediction_id=f"pred_{h1}",
                        h2_prediction_id=f"pred_{h2}",
                        contrast_dimension="mechanism",
                        reasoning="The two fixture predictions imply opposed traces.",
                    )
                ],
                discriminator_count=1,
                concern_detail="",
            )
        ],
        hypotheses_flagged=[],
        overall_quality="adequate",
        summary="Typed fixture partition.",
    )


def test_calibration_downgrades_low_supported_verdicts():
    calibrated = calibrate_synthesis_verdicts(_synthesis("supported"), _bayesian(0.003))
    verdict = calibrated.verdicts[0]

    assert verdict.status == "eliminated"
    assert "calibrated from supported to eliminated" in verdict.reasoning
    assert "0.003" in verdict.reasoning


def test_calibration_preserves_adequately_supported_verdicts():
    calibrated = calibrate_synthesis_verdicts(_synthesis("supported"), _bayesian(0.30, prior=0.20))

    assert calibrated.verdicts[0].status == "supported"
    assert "calibrated from" not in calibrated.verdicts[0].reasoning


def test_calibration_preserves_support_with_legitimate_sub_2x_trace():
    testing = TestingResult(
        evidence_likelihoods=[
            EvidenceLikelihood(
                evidence_id="e_weak",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h_low",
                        relative_likelihood=1.5,
                        diagnostic_type="straw_in_the_wind",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h_rival",
                        relative_likelihood=1.0,
                        diagnostic_type="straw_in_the_wind",
                    ),
                ],
                relevance=1.0,
                justification="An audited but limited trace favors the leading account.",
            )
        ]
    )

    calibrated = calibrate_synthesis_verdicts(
        _synthesis("supported"),
        _two_hypothesis_bayesian(),
        testing,
        partition_audit=_partition_audit(),
    )

    assert calibrated.verdicts[0].status == "supported"
    assert "Positive-support contract blockers" not in calibrated.verdicts[0].reasoning


def test_calibration_preserves_supported_with_target_favorable_discriminator():
    testing = TestingResult(
        evidence_likelihoods=[
            EvidenceLikelihood(
                evidence_id="e_moderate",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h_low",
                        relative_likelihood=2.1,
                        diagnostic_type="smoking_gun",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h_rival",
                        relative_likelihood=1.0,
                        diagnostic_type="hoop",
                    ),
                ],
                relevance=1.0,
                justification="The trace favors the target by more than two to one.",
                prediction_links=[
                    EvidencePredictionLink(
                        hypothesis_id="h_low",
                        prediction_id="pred_h_low",
                        assessment="observed",
                        directness="direct",
                        reasoning="The evidence directly observes the target prediction.",
                    )
                ],
            )
        ]
    )

    calibrated = calibrate_synthesis_verdicts(
        _synthesis("supported"),
        _two_hypothesis_bayesian(),
        testing,
        partition_audit=_partition_audit(),
    )

    assert calibrated.verdicts[0].status == "supported"


def test_calibration_overwrites_wrong_posterior_robustness():
    """Robustness is corrected structurally without leaking mutation history."""
    # Synthesis says "robust" but Bayesian computed "fragile"
    synthesis = _synthesis("supported")
    synthesis = synthesis.model_copy(update={"verdicts": [
        synthesis.verdicts[0].model_copy(update={"posterior_robustness": "robust"})
    ]})
    bayesian = BayesianResult(
        posteriors=[
            HypothesisPosterior(
                hypothesis_id="h_low",
                prior=0.20,
                updates=[],
                final_posterior=0.30,
                robustness="fragile",  # computed value differs from synthesis
            )
        ],
        ranking=["h_low"],
    )
    calibrated = calibrate_synthesis_verdicts(synthesis, bayesian)
    verdict = calibrated.verdicts[0]

    assert verdict.posterior_robustness == "fragile"
    assert verdict.reasoning == synthesis.verdicts[0].reasoning
    assert "posterior_robustness overwritten" not in verdict.reasoning


def test_calibration_does_not_touch_correct_robustness():
    """No note is added when verdict robustness already matches computed value."""
    calibrated = calibrate_synthesis_verdicts(_synthesis("supported"), _bayesian(0.30, prior=0.20))

    assert calibrated.verdicts[0].posterior_robustness == "moderate"
    assert "posterior_robustness" not in calibrated.verdicts[0].reasoning


def test_calibration_reconciles_key_evidence_with_likelihood_direction():
    synthesis = _synthesis("weakened")
    synthesis.verdicts[0].key_evidence_for = ["positive_trace"]
    synthesis.verdicts[0].key_evidence_against = [
        "source_silence:absence_h1"
    ]
    testing = TestingResult(
        evidence_likelihoods=[
            EvidenceLikelihood(
                evidence_id="source_silence:absence_h1",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h_low",
                        relative_likelihood=0.94,
                        diagnostic_type="hoop",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h_rival",
                        relative_likelihood=0.03,
                        diagnostic_type="hoop",
                    ),
                ],
                justification="The accepted silence is much more expected under h_low.",
            ),
            EvidenceLikelihood(
                evidence_id="positive_trace",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h_low",
                        relative_likelihood=0.2,
                        diagnostic_type="hoop",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h_rival",
                        relative_likelihood=0.8,
                        diagnostic_type="hoop",
                    ),
                ],
                justification="The positive trace is less expected under h_low.",
            ),
        ]
    )

    calibrated = calibrate_synthesis_verdicts(
        synthesis,
        _two_hypothesis_bayesian(target_posterior=0.30),
        testing,
    )

    assert calibrated.verdicts[0].key_evidence_for == [
        "source_silence:absence_h1"
    ]
    assert calibrated.verdicts[0].key_evidence_against == ["positive_trace"]


def test_calibration_passthrough_on_missing_hypothesis_id():
    """MED-4: verdict for unknown hypothesis_id passes through uncalibrated."""
    synthesis = SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h_orphan",
                status="strongly_supported",
                key_evidence_for=[],
                key_evidence_against=[],
                reasoning="Orphan verdict — no Bayesian entry.",
                steelman="No counter.",
                posterior_robustness="robust",
            )
        ],
        comparative_analysis="comp",
        analytical_narrative="narrative",
        limitations=[],
        suggested_further_tests=[],
    )
    bayesian = _bayesian(0.03)  # only has h_low
    calibrated = calibrate_synthesis_verdicts(synthesis, bayesian)
    verdict = calibrated.verdicts[0]

    # Should pass through unchanged — no Bayesian entry to calibrate against
    assert verdict.status == "strongly_supported"
    assert verdict.posterior_robustness == "robust"
    assert "calibrated" not in verdict.reasoning


def _likelihood(evidence_id: str, h1: float, h2: float) -> EvidenceLikelihood:
    favored = "h1" if h1 > h2 else "h2"
    return EvidenceLikelihood(
        evidence_id=evidence_id,
        hypothesis_likelihoods=[
            HypothesisLikelihood(
                hypothesis_id="h1",
                relative_likelihood=h1,
                diagnostic_type="smoking_gun",
            ),
            HypothesisLikelihood(
                hypothesis_id="h2",
                relative_likelihood=h2,
                diagnostic_type="smoking_gun",
            ),
        ],
        relevance=1.0,
        justification="Controlled diagnostic-strength fixture.",
        prediction_links=[
            EvidencePredictionLink(
                hypothesis_id=favored,
                prediction_id=f"pred_{favored}",
                assessment="observed",
                directness="direct",
                reasoning="The fixture directly observes the favored prediction.",
            )
        ],
    )


def test_favorable_diagnostic_strength_is_hypothesis_specific():
    testing = TestingResult(
        evidence_likelihoods=[_likelihood("e_rival", 1.0, 10.0)]
    )

    audit = _partition_audit("h1", "h2")
    h1 = favorable_diagnostic_strength_stats(testing, ["h1", "h2"], "h1", audit)
    h2 = favorable_diagnostic_strength_stats(testing, ["h1", "h2"], "h2", audit)

    assert h1["decisive_items"] == 0
    assert h2["decisive_items"] == 1


def test_moderate_traces_share_one_unit_when_their_lineage_is_dependent():
    testing = TestingResult(
        evidence_likelihoods=[
            _likelihood("e_same_event_1", 3.0, 1.0),
            _likelihood("e_same_event_2", 3.0, 1.0),
        ],
        dependence_clusters=[
            EvidenceCluster(
                evidence_ids=["e_same_event_1", "e_same_event_2"],
                reason="Two records of the same event.",
                lineage_type="same_event",
            )
        ],
    )

    stats = favorable_diagnostic_strength_stats(
        testing,
        ["h1", "h2"],
        "h1",
        _partition_audit("h1", "h2"),
    )

    assert stats["moderate_items"] == 2
    assert stats["independent_moderate_units"] == 1
