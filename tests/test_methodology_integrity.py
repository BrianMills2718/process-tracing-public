"""Plan 008 controls for corpus-conditional methodology integrity."""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest

from pt.pass_partition import (
    PartitionBlockedError,
    require_adequate_partition,
    run_partition,
)
from pt.pass_discriminator_audit import (
    DiscriminatorAuditBlockedError,
    _audit_response_model,
    _compact_audit_inputs,
    _reject_incoherent_evidence_rows,
    build_effective_testing,
    build_discriminator_candidates,
    discriminator_repair_context,
    enforce_rejected_discriminator_rows,
    require_discriminator_audit_integrity,
    run_discriminator_audit,
    testing_sha256 as _testing_sha256,
)
from pt.pass_hypothesize import validate_hypothesis_provenance
from pt.pass_mechanism_audit import build_mechanism_discriminator_context
from pt.pass_synthesize import _compact_extraction_context, _synthesis_response_model
from pt.pass_test import (
    _apply_evidence_exclusions,
    _testing_response_model,
    require_prediction_lineage_integrity,
)
from pt.pipeline import (
    _resolve_discriminator_audit,
    _resolve_partition,
    _run_core_passes,
)
from pt.source_lineage import source_span_lineage_issues
from pt.schemas import (
    Actor,
    CausalEdge,
    AcceptedDiscriminatorJudgment,
    DiscriminatorAudit,
    DiscriminatorAuditAttempt,
    DiscriminatorAuditResolution,
    Evidence,
    EvidenceCluster,
    EvidenceLikelihood,
    EvidencePredictionLink,
    Event,
    ExtractionResult,
    Hypothesis,
    HypothesisLikelihood,
    MergeSuggestionRefinement,
    HypothesisSpace,
    NewEvidence,
    PartitionAudit,
    Prediction,
    PriorSpecification,
    RefinementResult,
    RivalPairAudit,
    RejectedDiscriminatorJudgment,
    SourceSpan,
    SynthesisResult,
    TestingResult,
)


def _hypothesis(hypothesis_id: str) -> Hypothesis:
    return Hypothesis(
        id=hypothesis_id,
        description=f"Alternative causal configuration {hypothesis_id}",
        source="generated",
        generation_rationale="A theory-derived contrast with the other causal configurations.",
        theoretical_basis="A distinct causal theory.",
        causal_mechanism="A distinct observable process.",
        observable_predictions=[
            Prediction(
                id=f"pred_{hypothesis_id}_01",
                description=f"A trace unique to {hypothesis_id}",
            )
        ],
    )


def _space() -> HypothesisSpace:
    return HypothesisSpace(
        research_question="Why did the focal outcome occur rather than its salient alternative?",
        hypotheses=[_hypothesis("h1"), _hypothesis("h2"), _hypothesis("h3")],
    )


def _pair(h1: str, h2: str, **changes: object) -> RivalPairAudit:
    values: dict[str, object] = {
        "h1_id": h1,
        "h2_id": h2,
        "overlap_concern": False,
        "complementary_concern": False,
        "absorptive_concern": False,
        "prediction_contrasts": [
            {
                "h1_prediction_id": f"pred_{h1}_01",
                "h2_prediction_id": f"pred_{h2}_01",
                "contrast_dimension": "mechanism",
                "reasoning": "The fixture predictions identify opposed causal traces.",
            }
        ],
        "discriminator_count": 1,
        "concern_detail": "",
    }
    values.update(changes)
    return RivalPairAudit.model_validate(values)


def _audit(*pairs: RivalPairAudit, quality: str = "adequate") -> PartitionAudit:
    return PartitionAudit(
        research_question_adequate=True,
        rival_pairs=list(pairs),
        hypotheses_flagged=[],
        overall_quality=quality,
        summary="Typed audit fixture.",
    )


def test_complete_clean_partition_is_accepted() -> None:
    audit = _audit(_pair("h1", "h2"), _pair("h1", "h3"), _pair("h2", "h3"))

    with patch("pt.pass_partition.call_llm", return_value=audit):
        result = run_partition(_space())

    assert result.overall_quality == "adequate"
    assert result.decision_blockers == []
    require_adequate_partition(_space(), result)


def test_self_reported_discriminator_count_without_contrast_blocks() -> None:
    audit = _audit(
        _pair(
            "h1",
            "h2",
            prediction_contrasts=[],
            discriminator_count=99,
        ),
        _pair("h1", "h3"),
        _pair("h2", "h3"),
    )

    with patch("pt.pass_partition.call_llm", return_value=audit):
        result = run_partition(_space())

    assert result.rival_pairs[0].discriminator_count == 0
    assert any(
        "no valid concrete prediction contrast" in blocker
        for blocker in result.decision_blockers
    )


def test_wrong_owner_prediction_contrast_blocks() -> None:
    audit = _audit(
        _pair(
            "h1",
            "h2",
            prediction_contrasts=[
                {
                    "h1_prediction_id": "pred_h2_01",
                    "h2_prediction_id": "pred_h1_01",
                    "contrast_dimension": "mechanism",
                    "reasoning": "These IDs are intentionally assigned to the wrong owners.",
                }
            ],
        ),
        _pair("h1", "h3"),
        _pair("h2", "h3"),
    )

    with patch("pt.pass_partition.call_llm", return_value=audit):
        result = run_partition(_space())

    assert any(
        "invalid prediction contrast" in blocker for blocker in result.decision_blockers
    )


def test_missing_pair_blocks_even_when_llm_says_adequate() -> None:
    audit = _audit(_pair("h1", "h2"), _pair("h2", "h3"))

    with patch("pt.pass_partition.call_llm", return_value=audit):
        result = run_partition(_space())

    assert result.overall_quality == "needs_review"
    assert any("missing rival pairs" in blocker for blocker in result.decision_blockers)
    with pytest.raises(PartitionBlockedError, match="missing rival pairs"):
        require_adequate_partition(_space(), result)


def test_unknown_pair_id_blocks_before_testing() -> None:
    audit = _audit(
        _pair("h1", "h2"),
        _pair("h1", "h3"),
        _pair("h2", "h9"),
    )

    with patch("pt.pass_partition.call_llm", return_value=audit):
        result = run_partition(_space())

    assert any(
        "unknown hypothesis ids" in blocker for blocker in result.decision_blockers
    )
    with pytest.raises(PartitionBlockedError, match="unknown hypothesis ids"):
        require_adequate_partition(_space(), result)


def test_model_overall_verdict_cannot_create_an_untyped_blocker() -> None:
    audit = _audit(
        _pair("h1", "h2"),
        _pair("h1", "h3"),
        _pair("h2", "h3"),
        quality="needs_review",
    )

    with patch("pt.pass_partition.call_llm", return_value=audit):
        result = run_partition(_space())

    assert result.decision_blockers == []
    assert result.overall_quality == "adequate"
    require_adequate_partition(_space(), result)


def test_partition_repair_is_reaudited_before_acceptance(tmp_path: Path) -> None:
    invalid = _audit(
        _pair("h1", "h2", overlap_concern=True, prediction_contrasts=[]),
        _pair("h1", "h3"),
        _pair("h2", "h3"),
        quality="needs_review",
    )
    invalid.decision_blockers = ["pair h1<->h2: overlap"]
    invalid.cap_applied = True
    accepted = _audit(_pair("h1", "h2"), _pair("h1", "h3"), _pair("h2", "h3"))

    with (
        patch(
            "pt.pipeline.run_partition", side_effect=[invalid, accepted]
        ) as audit_call,
        patch("pt.pipeline.run_partition_repair", return_value=_space()) as repair_call,
    ):
        _, final_audit, resolution = _resolve_partition(
            ExtractionResult(summary="Fixture extraction."),
            _space(),
            model="fixture-model",
            repair_model="independent-repair-model",
            trace_id="partition-trace",
            output_dir=str(tmp_path),
            verbose=False,
            repair_attempts=1,
        )

    assert audit_call.call_count == 2
    repair_call.assert_called_once()
    assert repair_call.call_args.kwargs["model"] == "independent-repair-model"
    assert final_audit.overall_quality == "adequate"
    assert resolution.status == "accepted"
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_audit",
        "automated_repair_1",
    ]
    assert all(attempt.hypothesis_space is not None for attempt in resolution.attempts)
    assert resolution.attempts[-1].hypothesis_space == _space()
    assert (tmp_path / "partition.json").is_file()
    assert (tmp_path / "partition_resolution.json").is_file()


def test_manual_partition_edit_is_reaudited(tmp_path: Path) -> None:
    invalid = _audit(
        _pair("h1", "h2", complementary_concern=True, prediction_contrasts=[]),
        _pair("h1", "h3"),
        _pair("h2", "h3"),
        quality="needs_review",
    )
    invalid.decision_blockers = ["pair h1<->h2: complementarity"]
    invalid.cap_applied = True
    accepted = _audit(_pair("h1", "h2"), _pair("h1", "h3"), _pair("h2", "h3"))

    review = patch("pt.pipeline._default_partition_review", return_value=_space())
    with (
        patch(
            "pt.pipeline.run_partition", side_effect=[invalid, accepted]
        ) as audit_call,
        review as review_call,
    ):
        _, _, resolution = _resolve_partition(
            ExtractionResult(summary="Fixture extraction."),
            _space(),
            trace_id="partition-trace",
            output_dir=str(tmp_path),
            verbose=False,
            partition_review=True,
            repair_attempts=0,
        )

    review_call.assert_called_once()
    assert audit_call.call_count == 2
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_audit",
        "manual_review",
    ]


def test_exhausted_partition_repairs_fail_before_pass3(tmp_path: Path) -> None:
    invalid = _audit(
        _pair("h1", "h2", absorptive_concern=True, prediction_contrasts=[]),
        _pair("h1", "h3"),
        _pair("h2", "h3"),
        quality="needs_review",
    )
    invalid.decision_blockers = ["pair h1<->h2: absorption"]
    invalid.cap_applied = True

    with patch("pt.pipeline.run_partition", return_value=invalid):
        with pytest.raises(PartitionBlockedError, match="absorption"):
            _resolve_partition(
                ExtractionResult(summary="Fixture extraction."),
                _space(),
                trace_id="partition-trace",
                output_dir=str(tmp_path),
                verbose=False,
                repair_attempts=0,
            )

    assert (tmp_path / "partition_resolution.json").is_file()


def test_text_hypothesis_requires_known_generation_evidence() -> None:
    extraction = ExtractionResult(
        summary="Fixture extraction.",
        evidence=[Evidence(id="evi_1", description="Trace", source_text="A trace")],
    )
    text_hypothesis = _hypothesis("h1").model_copy(
        update={"source": "text", "generation_evidence_ids": []}
    )

    with pytest.raises(ValueError, match="must declare generation evidence ids"):
        validate_hypothesis_provenance(
            extraction,
            HypothesisSpace(research_question="Why?", hypotheses=[text_hypothesis]),
        )

    text_hypothesis.generation_evidence_ids = ["evi_unknown"]
    with pytest.raises(ValueError, match="unknown generation evidence ids"):
        validate_hypothesis_provenance(
            extraction,
            HypothesisSpace(research_question="Why?", hypotheses=[text_hypothesis]),
        )


def test_prior_specification_requires_typed_positive_complete_weights() -> None:
    with pytest.raises(ValueError):
        PriorSpecification.model_validate({"h1": 1.0, "h2": 1.0})

    specification = PriorSpecification(
        method="researcher",
        weights={"h1": 3.0, "h2": 1.0},
        rationale="A declared theoretical base-rate judgment.",
        evidence_ids=["evi_1"],
        external_source_refs=["doi:10.example/base-rate"],
    )
    assert specification.validate_for(["h1", "h2"], ["evi_1"]) is specification
    with pytest.raises(ValueError, match="coverage mismatch"):
        specification.validate_for(["h1", "h2", "h3"], ["evi_1"])


def test_generation_and_prior_evidence_are_visible_but_neutralized() -> None:
    hypotheses = _space()
    hypotheses.hypotheses[0].generation_evidence_ids = ["evi_generation"]
    likelihoods = [
        EvidenceLikelihood(
            evidence_id=evidence_id,
            hypothesis_likelihoods=[
                HypothesisLikelihood(
                    hypothesis_id=hypothesis.id,
                    relative_likelihood=index + 1.0,
                    diagnostic_type="smoking_gun",
                )
                for index, hypothesis in enumerate(hypotheses.hypotheses)
            ],
            relevance=1.0,
            justification="Pre-exclusion elicitation.",
        )
        for evidence_id in ["evi_generation", "evi_prior", "evi_test"]
    ]
    testing = TestingResult(
        evidence_likelihoods=likelihoods,
        dependence_clusters=[
            EvidenceCluster(
                evidence_ids=["evi_generation", "evi_test"],
                reason="Same event.",
                lineage_type="same_event",
            )
        ],
    )

    result = _apply_evidence_exclusions(testing, hypotheses, ["evi_prior"])

    assert [item.evidence_id for item in result.evidence_likelihoods] == [
        "evi_generation",
        "evi_prior",
        "evi_test",
    ]
    excluded = {item.evidence_id: item for item in result.evidence_exclusions}
    assert excluded["evi_generation"].reasons == ["hypothesis_generation"]
    assert excluded["evi_generation"].related_hypothesis_ids == ["h1"]
    assert excluded["evi_prior"].reasons == ["prior_input"]
    for evidence_id in excluded:
        item = next(
            candidate
            for candidate in result.evidence_likelihoods
            if candidate.evidence_id == evidence_id
        )
        assert item.relevance == 0.0
        assert {cell.relative_likelihood for cell in item.hypothesis_likelihoods} == {
            1.0
        }
    assert result.dependence_clusters == []


def test_llm_cluster_response_requires_lineage_type() -> None:
    response_model = _testing_response_model(
        evidence_ids=["evi_1", "evi_2"],
        hypothesis_ids=["h1", "h2"],
        prediction_ids=["pred_h1_01", "pred_h2_01"],
    )
    payload = {
        "evidence_likelihoods": [],
        "dependence_clusters": [
            {
                "evidence_ids": ["evi_1", "evi_2"],
                "reason": "Same event.",
                "dependence_strength": 0.8,
            }
        ],
    }

    with pytest.raises(ValueError, match="lineage_type"):
        response_model.model_validate(payload)


def test_llm_testing_response_requires_prediction_classifications() -> None:
    response_model = _testing_response_model(
        evidence_ids=["evi_1"],
        hypothesis_ids=["h1", "h2"],
        prediction_ids=["pred_h1_01", "pred_h2_01"],
    )

    assert "prediction_classifications" in response_model.model_json_schema()[
        "required"
    ]


@pytest.mark.parametrize("directness", [None, "indirect"])
def test_numerical_split_does_not_require_predeclared_direct_prediction_link(
    directness: str | None,
) -> None:
    space = HypothesisSpace(
        research_question="Why did the focal outcome occur?",
        hypotheses=[_hypothesis("h1"), _hypothesis("h2")],
    )
    audit = _audit(_pair("h1", "h2"))
    links = []
    if directness is not None:
        links = [
            EvidencePredictionLink(
                hypothesis_id="h1",
                prediction_id="pred_h1_01",
                assessment="observed",
                directness=directness,
                reasoning="Generic planning is only indirectly related to the prediction.",
            )
        ]
    testing = TestingResult(
        evidence_likelihoods=[
            EvidenceLikelihood(
                evidence_id="evi_generic_pre_coup_planning",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h1",
                        relative_likelihood=3.0,
                        diagnostic_type="smoking_gun",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h2",
                        relative_likelihood=1.0,
                        diagnostic_type="straw_in_the_wind",
                    ),
                ],
                relevance=1.0,
                justification=(
                    "Generic planning does not date the disputed constitutional selection."
                ),
                prediction_links=links,
            )
        ]
    )

    assert require_prediction_lineage_integrity(testing, space, audit) is testing
    assert testing.evidence_likelihoods[0].hypothesis_likelihoods[0].relative_likelihood == 3.0


def test_aligned_direct_prediction_link_is_retained_as_provenance() -> None:
    space = HypothesisSpace(
        research_question="Why did the focal outcome occur?",
        hypotheses=[_hypothesis("h1"), _hypothesis("h2")],
    )
    audit = _audit(_pair("h1", "h2"))
    testing = TestingResult(
        evidence_likelihoods=[
            EvidenceLikelihood(
                evidence_id="evi_direct_trace",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h1",
                        relative_likelihood=3.0,
                        diagnostic_type="smoking_gun",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h2",
                        relative_likelihood=1.0,
                        diagnostic_type="straw_in_the_wind",
                    ),
                ],
                relevance=1.0,
                justification="The passage directly observes h1's opposed prediction.",
                prediction_links=[
                    EvidencePredictionLink(
                        hypothesis_id="h1",
                        prediction_id="pred_h1_01",
                        assessment="observed",
                        directness="direct",
                        reasoning="The passage itself records the predicted h1 trace.",
                    )
                ],
            )
        ]
    )

    assert require_prediction_lineage_integrity(testing, space, audit) is testing


def _discriminator_fixture() -> tuple[
    ExtractionResult,
    HypothesisSpace,
    PartitionAudit,
    TestingResult,
]:
    space = HypothesisSpace(
        research_question="Why did the focal outcome occur?",
        hypotheses=[_hypothesis("h1"), _hypothesis("h2")],
    )
    audit = _audit(_pair("h1", "h2"))
    extraction = ExtractionResult(
        summary="One exact trace for semantic audit.",
        evidence=[
            Evidence(
                id="evi_selected_actor",
                description="The selected actor executed the operation.",
                source_text="The council selected A, and A executed the operation.",
                source_id="source_a",
                source_span_id="span_a_001",
                approximate_date="1799-11-10",
            )
        ],
    )
    testing = TestingResult(
        evidence_likelihoods=[
            EvidenceLikelihood(
                evidence_id="evi_selected_actor",
                hypothesis_likelihoods=[
                    HypothesisLikelihood(
                        hypothesis_id="h1",
                        relative_likelihood=3.0,
                        diagnostic_type="smoking_gun",
                    ),
                    HypothesisLikelihood(
                        hypothesis_id="h2",
                        relative_likelihood=1.0,
                        diagnostic_type="straw_in_the_wind",
                    ),
                ],
                relevance=0.9,
                justification=(
                    "Pass 3 treats actual selection as proof that h1's actor was indispensable."
                ),
                prediction_links=[
                    EvidencePredictionLink(
                        hypothesis_id="h1",
                        prediction_id="pred_h1_01",
                        assessment="observed",
                        directness="direct",
                        reasoning="The selected actor performed the operation described.",
                    )
                ],
            )
        ]
    )
    return extraction, space, audit, testing


def _accepted_discriminator_audit(
    extraction: ExtractionResult,
    space: HypothesisSpace,
    audit: PartitionAudit,
    testing: TestingResult,
) -> DiscriminatorAudit:
    candidates = build_discriminator_candidates(extraction, space, audit, testing)
    return DiscriminatorAudit(
        testing_sha256=_testing_sha256(testing),
        candidates=candidates,
        judgments=[
            AcceptedDiscriminatorJudgment(
                disposition="accepted",
                candidate_id=candidate.candidate_id,
                evidence_id=candidate.evidence_id,
                h1_id=candidate.h1_id,
                h2_id=candidate.h2_id,
                basis="predeclared_prediction",
                reasoning="The exact quote directly distinguishes the opposed fixture traces.",
            )
            for candidate in candidates
        ],
        reviewer_model="independent-fixture-model",
        summary="All proposed fixture discriminators pass exact-quote review.",
    )


def _rejected_discriminator_audit(
    extraction: ExtractionResult,
    space: HypothesisSpace,
    audit: PartitionAudit,
    testing: TestingResult,
) -> DiscriminatorAudit:
    candidates = build_discriminator_candidates(extraction, space, audit, testing)
    assert candidates
    candidate = candidates[0]
    return DiscriminatorAudit(
        testing_sha256=_testing_sha256(testing),
        candidates=candidates,
        judgments=[
            RejectedDiscriminatorJudgment(
                disposition="rejected",
                candidate_id=candidate.candidate_id,
                evidence_id=candidate.evidence_id,
                h1_id=candidate.h1_id,
                h2_id=candidate.h2_id,
                basis="unsupported_assertion",
                failure_class="counterfactual_not_identified",
                reasoning=(
                    "Actual selection and execution do not show that another actor could "
                    "not have produced the same outcome."
                ),
                repair_instruction=(
                    "Flatten this pair below 2x and remove the claimed direct necessity link."
                ),
            )
        ],
        reviewer_model="independent-fixture-model",
        summary="The proposed split confuses actual use with indispensability.",
    )


def test_discriminator_candidate_materializes_exact_semantic_context() -> None:
    extraction, space, audit, testing = _discriminator_fixture()

    candidates = build_discriminator_candidates(extraction, space, audit, testing)

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.evidence_source_text == (
        "The council selected A, and A executed the operation."
    )
    assert candidate.source_span_id == "span_a_001"
    assert candidate.raw_likelihood_ratio == 3.0
    assert candidate.favored_hypothesis_id == "h1"
    assert candidate.aligned_prediction_ids == ["pred_h1_01"]
    assert candidate.accepted_prediction_contrasts[0].h2_prediction_id == "pred_h2_01"


def test_semantic_audit_preserves_inductive_split_and_rejects_shared_compatibility() -> None:
    extraction, space, partition, testing = _discriminator_fixture()
    inductive = testing.evidence_likelihoods[0].model_copy(deep=True)
    inductive.evidence_id = "evi_inductive"
    inductive.hypothesis_likelihoods[0].relative_likelihood = 1.5
    inductive.justification = "A distinct same-case sequence clue favors h1."
    shared = testing.evidence_likelihoods[0].model_copy(deep=True)
    shared.evidence_id = "evi_shared"
    shared.justification = "The shared outcome is asserted to favor h1."
    testing.evidence_likelihoods = [inductive, shared]
    extraction.evidence = [
        extraction.evidence[0].model_copy(
            update={
                "id": "evi_inductive",
                "description": "A distinct sequence clue occurred.",
                "source_text": "A private instruction preceded the public operation.",
            },
            deep=True,
        ),
        extraction.evidence[0].model_copy(
            update={
                "id": "evi_shared",
                "description": "The shared outcome occurred.",
                "source_text": "The operation occurred.",
            },
            deep=True,
        ),
    ]
    candidates = build_discriminator_candidates(extraction, space, partition, testing)
    assert [candidate.raw_likelihood_ratio for candidate in candidates] == [1.5, 3.0]
    audit = DiscriminatorAudit(
        testing_sha256=_testing_sha256(testing),
        inference_mode="theory_first",
        candidates=candidates,
        judgments=[
            AcceptedDiscriminatorJudgment(
                disposition="accepted",
                candidate_id=candidates[0].candidate_id,
                evidence_id="evi_inductive",
                h1_id="h1",
                h2_id="h2",
                basis="inductively_discovered_clue",
                reasoning="The prior private instruction is a distinct sequence clue.",
            ),
            RejectedDiscriminatorJudgment(
                disposition="rejected",
                candidate_id=candidates[1].candidate_id,
                evidence_id="evi_shared",
                h1_id="h1",
                h2_id="h2",
                basis="shared_compatibility",
                failure_class="shared_prediction",
                reasoning="Both accounts predict that the operation occurs.",
                repair_instruction="Neutralize this comparison as shared compatibility.",
            ),
        ],
        reviewer_model="fixture-reviewer",
        summary="One inductive clue passes and one shared outcome does not.",
    )

    effective, changed = build_effective_testing(testing, audit)

    assert changed == ["evi_inductive", "evi_shared"]
    inductive_values = [
        cell.relative_likelihood
        for cell in effective.evidence_likelihoods[0].hypothesis_likelihoods
    ]
    shared_values = [
        cell.relative_likelihood
        for cell in effective.evidence_likelihoods[1].hypothesis_likelihoods
    ]
    assert inductive_values[0] / inductive_values[1] == pytest.approx(1.5)
    assert shared_values[0] == pytest.approx(shared_values[1])
    assert testing.evidence_likelihoods[1].hypothesis_likelihoods[0].relative_likelihood == 3.0

    resolution = DiscriminatorAuditResolution(
        status="accepted",
        attempts=[
            DiscriminatorAuditAttempt(
                attempt=1,
                action="semantic_projection",
                testing_sha256=audit.testing_sha256,
                audit=audit,
            )
        ],
        final_audit=audit,
        effective_testing=effective,
    )
    mechanism_context = build_mechanism_discriminator_context(resolution)
    assert [item.evidence_id for item in mechanism_context.accepted] == [
        "evi_inductive"
    ]
    assert [item.evidence_id for item in mechanism_context.prior_rejections] == [
        "evi_shared"
    ]


def test_discriminator_response_requires_structural_rejection_fields() -> None:
    response_model = _audit_response_model(["disc_001"])

    with pytest.raises(ValueError, match="repair_instruction"):
        response_model.model_validate(
            {
                "judgments": [
                    {
                        "disposition": "rejected",
                        "candidate_id": "disc_001",
                        "basis": "shared_compatibility",
                        "failure_class": "compatible_with_both",
                        "reasoning": "Both rivals predict this shared outcome.",
                    }
                ],
                "summary": "The candidate does not distinguish the rivals.",
            }
        )


def test_independent_auditor_can_reject_counterfactual_self_certification() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    response_model = _audit_response_model(["disc_001"])
    response = response_model.model_validate(
        {
            "judgments": [
                {
                    "disposition": "rejected",
                    "candidate_id": "disc_001",
                    "basis": "unsupported_assertion",
                    "failure_class": "counterfactual_not_identified",
                    "reasoning": (
                        "The quote records actual use but not necessity or failed substitutes."
                    ),
                    "repair_instruction": (
                        "Flatten this pair below 2x unless a comparative trace exists."
                    ),
                }
            ],
            "summary": "Actual use is not evidence of indispensability.",
        }
    )

    with patch("pt.pass_discriminator_audit.call_llm", return_value=response):
        result = run_discriminator_audit(
            extraction,
            space,
            audit,
            testing,
            model="independent-model",
            trace_id="semantic-audit",
        )

    assert result.rejected_count == 1
    assert result.judgments[0].disposition == "rejected"
    assert result.decision_blockers
    assert result.reviewer_model == "independent-model"


def test_discriminator_auditor_receives_non_evidentiary_source_scope() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    response_model = _audit_response_model(["disc_001"])
    response = response_model.model_validate(
        {
            "judgments": [
                {
                    "disposition": "rejected",
                    "candidate_id": "disc_001",
                    "basis": "unsupported_assertion",
                    "failure_class": "trace_production_confound",
                    "reasoning": "The transmission path can explain the apparent asymmetry.",
                    "repair_instruction": "Flatten this pair below 2x.",
                }
            ],
            "summary": "The source transmission path is material to the split.",
        }
    )

    with patch(
        "pt.pass_discriminator_audit.call_llm", return_value=response
    ) as audit_call:
        run_discriminator_audit(
            extraction,
            space,
            audit,
            testing,
            model="independent-model",
            trace_id="source-scope-audit",
            source_scope_context=(
                "class=scholarly archival analysis with transcribed primary excerpts"
            ),
        )

    prompt = audit_call.call_args.args[0]
    assert "Non-evidentiary source-scope context" in prompt
    assert "scholarly archival analysis with transcribed primary excerpts" in prompt
    assert "it is not evidence that the historical claim is true" in prompt


def test_discriminator_audit_prompt_inputs_deduplicate_exact_quotes() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    candidates = build_discriminator_candidates(extraction, space, audit, testing)
    duplicate = candidates[0].model_copy(
        update={"candidate_id": "disc_002"},
        deep=True,
    )

    compact, quotes, evidence, rivals = _compact_audit_inputs(
        [candidates[0], duplicate]
    )

    assert len(compact) == 2
    assert len(quotes) == 1
    assert len(evidence) == 1
    assert len(rivals) == 1
    assert compact[0]["evidence_id"] == compact[1]["evidence_id"]
    assert compact[0]["rival_pair_id"] == compact[1]["rival_pair_id"]
    assert "evidence_source_text" not in compact[0]
    assert quotes[0]["exact_quote"] == candidates[0].evidence_source_text


def test_discriminator_quote_registry_preserves_distinct_source_provenance() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    candidates = build_discriminator_candidates(extraction, space, audit, testing)
    same_words_different_source = candidates[0].model_copy(
        update={
            "candidate_id": "disc_002",
            "evidence_id": "evi_same_words_elsewhere",
            "source_id": "source_b",
            "source_span_id": "span_b_001",
        },
        deep=True,
    )

    _, quotes, evidence, _ = _compact_audit_inputs(
        [candidates[0], same_words_different_source]
    )

    assert len(quotes) == 2
    assert {quote["source_id"] for quote in quotes} == {"source_a", "source_b"}
    quote_by_id = {quote["quote_id"]: quote for quote in quotes}
    for item in evidence:
        assert quote_by_id[item["source_quote_id"]]["source_id"] == item["source_id"]


def test_synthesis_extraction_context_bounds_repeated_source_text() -> None:
    extraction, _, _, _ = _discriminator_fixture()
    extraction.evidence[0].source_text = "grounded quote " + ("tail " * 1000)
    extraction.evidence[0].source_quote = "grounded quote"

    compact = _compact_extraction_context(extraction)
    rendered = str(compact)

    assert "grounded quote" in rendered
    assert "tail tail tail" not in rendered
    assert "source_text" not in rendered


def test_discriminator_repair_context_normalizes_repeated_candidate_data() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    rejected = _rejected_discriminator_audit(extraction, space, audit, testing)

    context = discriminator_repair_context(rejected)

    assert "Normalized rejected-discriminator context" in context
    assert context.count(rejected.candidates[0].evidence_source_text) == 1
    assert rejected.judgments[0].candidate_id in context
    assert rejected.judgments[0].failure_class in context


def test_accepted_flat_audit_row_requires_coherent_cross_fields() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    response_model = _audit_response_model(["disc_001"])
    response = response_model.model_validate(
        {
            "judgments": [
                {
                    "disposition": "accepted",
                    "candidate_id": "disc_001",
                    "basis": "predeclared_prediction",
                    "failure_class": "not_applicable",
                    "reasoning": (
                        "The exact quote directly distinguishes the opposed traces."
                    ),
                    "repair_instruction": "Unused for an accepted judgment.",
                }
            ],
            "summary": "The proposed discriminator passes exact-quote review.",
        }
    )

    with patch("pt.pass_discriminator_audit.call_llm", return_value=response):
        result = run_discriminator_audit(
            extraction,
            space,
            audit,
            testing,
            model="independent-model",
            trace_id="semantic-audit-flat-acceptance",
        )

    assert result.accepted_count == 1
    assert result.rejected_count == 0


def test_discriminator_response_rejects_accepted_shared_compatibility() -> None:
    response_model = _audit_response_model(["disc_001"])

    with pytest.raises(ValueError, match="accepted discriminator cannot use basis"):
        response_model.model_validate(
            {
                "judgments": [
                    {
                        "disposition": "accepted",
                        "candidate_id": "disc_001",
                        "basis": "shared_compatibility",
                        "failure_class": "not_applicable",
                        "reasoning": "Both rivals can accommodate the quoted trace.",
                        "repair_instruction": "No repair is applicable to acceptance.",
                    }
                ],
                "summary": "The contradictory acceptance must be repaired.",
            }
        )


def test_incoherent_discriminator_row_is_conservatively_rejected() -> None:
    extraction, space, partition, testing = _discriminator_fixture()
    audit = _accepted_discriminator_audit(extraction, space, partition, testing)

    resolved = _reject_incoherent_evidence_rows(
        audit.candidates,
        audit.judgments,
        [audit.candidates[0].evidence_id],
    )

    assert all(item.disposition == "rejected" for item in resolved)
    assert all(item.failure_class == "other" for item in resolved)
    assert all(item.basis == "unsupported_assertion" for item in resolved)


def test_discriminator_response_uses_flat_native_schema() -> None:
    schema = _audit_response_model(["disc_001"]).model_json_schema()

    judgment_schema = schema["properties"]["judgments"]["items"]
    assert "oneOf" not in judgment_schema
    assert "anyOf" not in judgment_schema


def test_complete_accepted_audit_is_bound_to_exact_testing_hash() -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    accepted = _accepted_discriminator_audit(extraction, space, audit, testing)
    resolution = DiscriminatorAuditResolution(
        status="accepted",
        attempts=[
            DiscriminatorAuditAttempt(
                attempt=1,
                action="initial_semantic_audit",
                testing_sha256=accepted.testing_sha256,
                audit=accepted,
            )
        ],
        final_audit=accepted,
    )

    assert (
        require_discriminator_audit_integrity(
            resolution,
            extraction,
            space,
            audit,
            testing,
        )
        is resolution
    )

    changed = testing.model_copy(deep=True)
    changed.evidence_likelihoods[0].relevance = 0.8
    with pytest.raises(ValueError, match="stale"):
        require_discriminator_audit_integrity(
            resolution,
            extraction,
            space,
            audit,
            changed,
        )


def test_rejected_audit_reelicits_pass3_and_reaudits(tmp_path: Path) -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    rejected = _rejected_discriminator_audit(extraction, space, audit, testing)
    flattened = testing.model_copy(deep=True)
    flattened.evidence_likelihoods[0].hypothesis_likelihoods[
        0
    ].relative_likelihood = 1.5
    flattened.evidence_likelihoods[0].prediction_links = []
    accepted = _accepted_discriminator_audit(extraction, space, audit, flattened)

    with (
        patch(
            "pt.pipeline.run_discriminator_audit",
            side_effect=[rejected, accepted],
        ) as audit_call,
        patch("pt.pipeline.run_test", return_value=flattened) as test_call,
    ):
        final_testing, resolution = _resolve_discriminator_audit(
            extraction,
            space,
            audit,
            testing,
            analyst_model="analyst-model",
            audit_model="independent-model",
            trace_id="semantic-repair",
            prior_evidence_ids=[],
            repair_attempts=1,
            output_dir=str(tmp_path),
            verbose=False,
        )

    assert audit_call.call_count == 2
    test_call.assert_called_once()
    assert (
        "counterfactual_not_identified"
        in (test_call.call_args.kwargs["discriminator_audit_context"])
    )
    assert final_testing.semantic_audit_complete
    assert final_testing.evidence_likelihoods[0].hypothesis_likelihoods[0].relative_likelihood / final_testing.evidence_likelihoods[0].hypothesis_likelihoods[1].relative_likelihood == pytest.approx(1.5)
    assert resolution.status == "accepted"
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_semantic_audit",
        "pass3_reelicitation_1",
    ]
    assert (tmp_path / "discriminator_audit_resolution.json").is_file()


def test_exhausted_repairs_create_separate_effective_vector(tmp_path: Path) -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    rejected = _rejected_discriminator_audit(extraction, space, audit, testing)
    enforced, evidence_ids = enforce_rejected_discriminator_rows(testing, rejected)

    with (
        patch(
            "pt.pipeline.run_discriminator_audit",
            side_effect=[rejected, rejected],
        ) as audit_call,
        patch("pt.pipeline.run_test", return_value=testing) as test_call,
    ):
        final_testing, resolution = _resolve_discriminator_audit(
            extraction,
            space,
            audit,
            testing,
            analyst_model="analyst-model",
            audit_model="independent-model",
            trace_id="semantic-terminal-enforcement",
            prior_evidence_ids=[],
            repair_attempts=1,
            output_dir=str(tmp_path),
            verbose=False,
        )

    assert evidence_ids == [rejected.candidates[0].evidence_id]
    assert audit_call.call_count == 2
    test_call.assert_called_once()
    assert resolution.status == "accepted"
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_semantic_audit",
        "pass3_reelicitation_1",
    ]
    row = final_testing.evidence_likelihoods[0]
    values = [cell.relative_likelihood for cell in row.hypothesis_likelihoods]
    assert values[0] == pytest.approx(values[1])
    assert "separate effective likelihood vector" in row.justification
    assert [
        cell.relative_likelihood
        for cell in testing.evidence_likelihoods[0].hypothesis_likelihoods
    ] == [3.0, 1.0]
    assert resolution.effective_testing == final_testing


def test_default_zero_reelicitation_projects_audit_directly(tmp_path: Path) -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    rejected = _rejected_discriminator_audit(extraction, space, audit, testing)
    enforced, _ = enforce_rejected_discriminator_rows(testing, rejected)

    with (
        patch(
            "pt.pipeline.run_discriminator_audit",
            return_value=rejected,
        ),
        patch("pt.pipeline.run_test") as test_call,
    ):
        final_testing, resolution = _resolve_discriminator_audit(
            extraction,
            space,
            audit,
            testing,
            analyst_model="analyst-model",
            audit_model="independent-model",
            trace_id="semantic-default-enforcement",
            prior_evidence_ids=[],
            output_dir=str(tmp_path),
            verbose=False,
        )

    test_call.assert_not_called()
    assert resolution.status == "accepted"
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_semantic_audit",
    ]
    assert final_testing == enforced
    assert resolution.effective_testing == enforced


def test_zero_terminal_enforcement_preserves_strict_block_mode(
    tmp_path: Path,
) -> None:
    extraction, space, audit, testing = _discriminator_fixture()
    rejected = _rejected_discriminator_audit(extraction, space, audit, testing)

    with (
        patch("pt.pipeline.run_discriminator_audit", return_value=rejected),
    ):
        with pytest.raises(
            DiscriminatorAuditBlockedError,
            match="blocked before Bayesian updating",
        ):
            _resolve_discriminator_audit(
                extraction,
                space,
                audit,
                testing,
                analyst_model="analyst-model",
                audit_model="independent-model",
                trace_id="semantic-block",
                prior_evidence_ids=[],
                repair_attempts=0,
                terminal_enforcement_attempts=0,
                output_dir=str(tmp_path),
                verbose=False,
            )

    artifact = (tmp_path / "discriminator_audit_resolution.json").read_text(
        encoding="utf-8"
    )
    assert '"status": "blocked"' in artifact


def test_advisory_only_refinement_has_no_material_changes() -> None:
    refinement = RefinementResult(
        hypothesis_refinements=[
            MergeSuggestionRefinement(
                hypothesis_id="h1_h2_merge_suggestion",
                refinement_type="merge_suggestion",
                description="Consider a combined configuration.",
            )
        ],
        analyst_notes="No state change is justified by the second reading.",
    )

    assert refinement.has_material_changes() is False


def test_new_evidence_is_a_material_refinement_change() -> None:
    refinement = RefinementResult(
        new_evidence=[
            NewEvidence(
                id="evi_ref_01",
                description="A newly recovered decision trace.",
                source_text="The source records the decision trace.",
                rationale="It was omitted from the first extraction.",
            )
        ],
        analyst_notes="The evidence inventory changes.",
    )

    assert refinement.has_material_changes() is True


def test_pass3_prompt_does_not_force_likelihood_shape() -> None:
    prompt = (
        Path(__file__).parents[1] / "pt" / "prompts" / "pass3_test.yaml"
    ).read_text(encoding="utf-8")

    assert "do not give equal" not in prompt.lower()
    assert "varied magnitudes" not in prompt.lower()
    assert "no hypothesis is favored by *all* evidence" not in prompt.lower()
    assert "no straw-in-the-wind monoculture" not in prompt.lower()
    assert "do not manufacture divergence" in prompt.lower()
    assert "keep the pair below 2x" not in prompt.lower()
    assert "interpretive cap" not in prompt.lower()
    assert "ratio cap" in prompt.lower()
    assert "do not tune" in prompt.lower()


def test_synthesis_schema_rejects_rank_stability_contradiction() -> None:
    response_model = _synthesis_response_model("unstable")
    payload = {
        "verdicts": [],
        "comparative_analysis": "The corpus does not stabilize the ranking.",
        "analytical_narrative": "Sensitivity reverses the leading rank.",
        "rank_stability": "stable",
        "limitations": [],
        "suggested_further_tests": [],
    }

    with pytest.raises(ValueError, match="unstable"):
        response_model.model_validate(payload)


def test_synthesis_prompt_never_treats_unextractable_silence_as_evidence() -> None:
    prompt = (
        Path(__file__).parents[1] / "pt" / "prompts" / "pass4_synthesize.yaml"
    ).read_text(encoding="utf-8")
    normalized = " ".join(prompt.split())

    assert "Only a finding with `would_be_extractable: true` may weaken" in normalized
    assert "is NOT evidence against that hypothesis" in normalized
    assert "limits adjudication/claim scope" in normalized


def test_synthesis_prompt_requires_entailment_direction_and_dual_sensitivity() -> None:
    prompt = (
        Path(__file__).parents[1] / "pt" / "prompts" / "pass4_synthesize.yaml"
    ).read_text(encoding="utf-8")
    normalized = " ".join(prompt.split())

    assert "Every historical detail must be entailed" in normalized
    assert "verify the direction against the supplied likelihood vector" in normalized
    assert "prior-sensitive" in normalized
    assert "never use one to imply the other is stable" in normalized


def test_synthesis_prompt_accepts_only_terminal_prose_repair_constraints() -> None:
    prompt = (
        Path(__file__).parents[1] / "pt" / "prompts" / "pass4_synthesize.yaml"
    ).read_text(encoding="utf-8")
    normalized = " ".join(prompt.split())

    assert "{{ terminal_repair_context }}" in prompt
    assert "may narrow or remove terminal prose" in normalized
    assert "must never change the supplied evidence" in normalized
    assert "reviewer support diagnosis is instruction-only" in normalized
    assert 'Do not mention, count, or name "gates"' in normalized
    assert 'never write "both verdict gates failed."' in normalized


def test_synthesis_prompt_allows_concise_indeterminate_reporting() -> None:
    prompt = (
        Path(__file__).parents[1] / "pt" / "prompts" / "pass4_synthesize.yaml"
    ).read_text(encoding="utf-8")
    normalized = " ".join(prompt.split())

    assert 'version: "1.7"' in prompt
    assert "8-12 sentences" not in normalized
    assert "4-6 paragraphs" not in normalized
    assert "most damaged" not in normalized
    assert "evidence surprised you" not in normalized
    assert "do not add claims to reach a paragraph or sentence target" in normalized
    assert "If the diagnostic matrix records no realized discriminator" in normalized
    assert "Do not use superlatives or rhetorical test labels" in normalized
    assert (
        "Discuss absence of evidence only when the typed absence artifact contains a finding"
        in normalized
    )
    assert "`observed_sequence` supports chronology only" in normalized
    assert "no causal production link" in normalized


def test_synthesis_schema_descriptions_do_not_restore_prose_minimums() -> None:
    schema = SynthesisResult.model_json_schema()

    assert "3-5 paragraph" not in str(schema)
    assert "passionate advocate" not in str(schema)
    assert (
        schema["properties"]["analytical_narrative"]["description"]
        == "Evidence-bound analytical narrative whose length follows the findings, "
        "including a concise indeterminate result when warranted"
    )


def test_mechanism_prompt_does_not_turn_support_diagnosis_into_absence_claim() -> None:
    prompt = (
        Path(__file__).parents[1]
        / "pt"
        / "prompts"
        / "pass_mechanism_trace.yaml"
    ).read_text(encoding="utf-8")
    normalized = " ".join(prompt.split())

    assert "reviewer support diagnosis explains why the old claim exceeded" in normalized
    assert "Never copy or paraphrase that diagnosis" in normalized
    assert "Delete the forbidden proposition instead of replacing it" in normalized
    assert "Phrase a needed future test as the evidence to seek" in normalized


def test_source_lineage_rejects_unsupported_causal_edge() -> None:
    source_text = "Source A records that the committee rejected the decree."
    extraction = ExtractionResult(
        summary="A committee process.",
        actors=[
            Actor(
                id="actor_committee",
                name="Committee",
                description="The committee considered the decree.",
            )
        ],
        events=[Event(id="evt_rejection", description="The decree was rejected.")],
        evidence=[
            Evidence(
                id="evi_rejection",
                description="The committee rejected the decree.",
                source_text=source_text,
                source_id="source_a",
                source_span_id="span_c01_001",
                source_quote="committee rejected the decree",
            )
        ],
        causal_edges=[
            CausalEdge(
                source_id="actor_committee",
                target_id="evt_rejection",
                relationship="rejected",
            )
        ],
        source_spans=[
            SourceSpan(
                id="span_c01_001",
                source_text=source_text,
                source_text_sha256=hashlib.sha256(source_text.encode()).hexdigest(),
                allowed_source_ids=["source_a"],
                attribution="explicit_marker",
            )
        ],
    )

    issues = source_span_lineage_issues(
        extraction,
        require_catalog=True,
        require_packet_attribution=True,
    )

    assert issues == [
        "causal edge actor_committee->evt_rejection lacks source-grounded support"
    ]


def test_source_lineage_accepts_edge_supported_by_grounded_evidence() -> None:
    source_text = "Source A records that the committee rejected the decree."
    extraction = ExtractionResult(
        summary="A committee process.",
        actors=[
            Actor(
                id="actor_committee",
                name="Committee",
                description="The committee considered the decree.",
            )
        ],
        events=[Event(id="evt_rejection", description="The decree was rejected.")],
        evidence=[
            Evidence(
                id="evi_rejection",
                description="The committee rejected the decree.",
                source_text=source_text,
                source_id="source_a",
                source_span_id="span_c01_001",
                source_quote="committee rejected the decree",
            )
        ],
        causal_edges=[
            CausalEdge(
                source_id="actor_committee",
                target_id="evt_rejection",
                relationship="rejected",
                support_evidence_ids=["evi_rejection"],
            )
        ],
        source_spans=[
            SourceSpan(
                id="span_c01_001",
                source_text=source_text,
                source_text_sha256=hashlib.sha256(source_text.encode()).hexdigest(),
                allowed_source_ids=["source_a"],
                attribution="explicit_marker",
            )
        ],
    )

    assert (
        source_span_lineage_issues(
            extraction,
            require_catalog=True,
            require_packet_attribution=True,
        )
        == []
    )
