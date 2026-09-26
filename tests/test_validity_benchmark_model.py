from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from pt.schemas import BayesianResult, DiscriminatorAudit, HypothesisPosterior, TestingResult
from pt.validity_benchmark import FAMILIES, generate_bundle
from pt.validity_benchmark_model import (
    NarrativeJudgment,
    NarrativeResponse,
    TaskReceipt,
    _duplicate_overcounting_ratio,
    apply_entity_substitution,
    apply_label_permutation,
    build_case_contracts,
    build_execution_plan,
    build_partition_split_contracts,
    execution_plan_sha256,
    require_paid_execution_custody,
    run_narrative_baseline,
    run_score_path,
    seal_complete_batch,
)


def test_public_case_adapts_to_an_adequate_real_product_boundary() -> None:
    case = generate_bundle().public_cases[0]
    contracts = build_case_contracts(case)

    assert [item.id for item in contracts.extraction.evidence] == [
        item.id for item in case.evidence
    ]
    assert all("Context window:" in item.source_text for item in contracts.extraction.evidence)
    assert contracts.partition_audit.overall_quality == "adequate"
    assert not contracts.partition_audit.decision_blockers
    assert len(contracts.partition_audit.rival_pairs) == 3


def test_score_adapter_calls_production_test_audit_projection_and_update() -> None:
    case = generate_bundle().public_cases[0]
    testing = TestingResult(evidence_likelihoods=[])
    audit = DiscriminatorAudit(
        testing_sha256="0" * 64,
        inference_mode="theory_first",
        candidates=[],
        judgments=[],
        reviewer_model="fixture",
        summary="No non-equal comparisons in fixture.",
    )
    bayesian = BayesianResult(
        posteriors=[
            HypothesisPosterior(
                hypothesis_id="h1",
                prior=1 / 3,
                final_posterior=1 / 3,
                log_bayes_factor=0.0,
                updates=[],
                robustness="fragile",
            )
        ],
        ranking=["h1"],
    )
    with (
        patch("pt.validity_benchmark_model.run_test", return_value=testing) as test_call,
        patch("pt.validity_benchmark_model.run_discriminator_audit", return_value=audit) as audit_call,
        patch("pt.validity_benchmark_model.build_effective_testing", return_value=(testing, [])) as projection_call,
        patch("pt.validity_benchmark_model.run_bayesian_update", return_value=bayesian) as update_call,
    ):
        result = run_score_path(case, model="fixture/model", trace_id="plan043/dev/case")

    assert result.normalized_support == {"h1": 1 / 3}
    assert test_call.call_args.kwargs["trace_id"].endswith("/score")
    assert audit_call.call_args.kwargs["trace_id"].endswith("/separate-audit")
    projection_call.assert_called_once_with(testing, audit)
    assert update_call.call_args.kwargs["include_residual"] is False


def test_paid_custody_rejects_dirty_checkout_before_reading_answers() -> None:
    with patch(
        "pt.validity_benchmark_model._git", return_value=b" M tracked-file\n"
    ):
        with pytest.raises(ValueError, match="clean before paid dispatch"):
            require_paid_execution_custody(
                Path("."), expected_manifest_sha256="0" * 64
            )


def test_narrative_baseline_is_magnitude_free_and_retains_exact_ties() -> None:
    case = generate_bundle().public_cases[0]
    response = NarrativeResponse(
        judgments=[
            NarrativeJudgment(
                evidence_id=evidence.id,
                hypothesis_id=hypothesis.id,
                direction="tied",
                reasoning="The admitted item does not distinguish this rival.",
            )
            for evidence in case.evidence
            for hypothesis in case.hypotheses
        ],
        summary="All admitted items are nondiagnostic in this fixture.",
    )
    with patch("pt.validity_benchmark_model.call_llm", return_value=response) as call:
        ranking = run_narrative_baseline(
            case, model="fixture/model", trace_id="plan043/calibration/case"
        )

    assert ranking.support == {"h1": 0.0, "h2": 0.0, "h3": 0.0}
    assert ranking.top_hypothesis_ids == ["h1", "h2", "h3"]
    prompt = call.call_args.args[0]
    assert "Do not emit probabilities, likelihoods" in prompt
    assert call.call_args.kwargs["max_tokens"] == 4_000


def test_stress_variants_are_materialized_without_latent_answers() -> None:
    case = generate_bundle().public_cases[-1]
    labels = apply_label_permutation(case)
    entity = apply_entity_substitution(case)
    partition = build_partition_split_contracts(case)

    mapping = next(
        item.payload for item in case.stress_variants if item.kind == "label_permutation"
    )
    assert {item.id for item in labels.hypotheses} == set(mapping.values())
    assert "Napoleon Bonaparte" in entity.research_question
    assert "Aster" not in entity.research_question
    split_ids = {item.id for item in partition.contracts.hypothesis_space.hypotheses}
    assert partition.parent_id not in split_ids
    assert set(partition.child_ids) <= split_ids
    assert partition.contracts.partition_audit.overall_quality == "adequate"


def test_execution_plan_is_balanced_and_has_an_honest_observed_call_limit() -> None:
    bundle = generate_bundle()
    plan = build_execution_plan(bundle.public_cases)

    assert plan.planned_worst_case_logical_calls == 2088
    assert plan.actual_logical_call_limit == 900
    assert len(plan.tasks) == 376
    assert len(plan.held_out_case_ids) == 96
    repetition_cases = [
        case for case in bundle.public_cases if case.case_id in plan.repetition_case_ids
    ]
    assert {family: sum(case.family == family for case in repetition_cases) for family in FAMILIES} == {
        family: 4 for family in FAMILIES
    }
    entity_cases = [
        case
        for case in bundle.public_cases
        if case.case_id in plan.entity_stress_case_ids
    ]
    assert {
        family: sum(case.family == family for case in entity_cases)
        for family in FAMILIES
    } == {family: 4 for family in FAMILIES}
    assert len(execution_plan_sha256(plan)) == 64


def test_duplicate_ratio_uses_actual_support_shifts_not_detection_constants() -> None:
    scores = {
        "e3": {"h1": 0.80, "h2": 0.30, "h3": 0.20},
        "e4": {"h1": 0.70, "h2": 0.35, "h3": 0.25},
    }

    recognized = _duplicate_overcounting_ratio(
        scores, [("e3", "e4")], [("e3", "e4")]
    )
    unrecognized = _duplicate_overcounting_ratio(
        scores, [("e3", "e4")], []
    )

    assert recognized != 1.0
    assert unrecognized != 2.0
    assert unrecognized == pytest.approx(2.0 * recognized)


def test_duplicate_ratio_has_expected_identical_copy_limits() -> None:
    vector = {"h1": 0.80, "h2": 0.30, "h3": 0.20}
    scores = {"e3": vector, "e4": dict(vector)}

    assert _duplicate_overcounting_ratio(
        scores, [("e3", "e4")], [("e3", "e4")]
    ) == pytest.approx(1.0)
    assert _duplicate_overcounting_ratio(
        scores, [("e3", "e4")], []
    ) == pytest.approx(2.0)


def test_batch_seal_requires_complete_receipts_and_enforces_missing_data_gate() -> None:
    plan = build_execution_plan(generate_bundle().public_cases)

    with pytest.raises(ValueError, match="complete execution-task receipt coverage"):
        seal_complete_batch(plan, [])

    receipts = [
        TaskReceipt(
            task_id=task.task_id,
            status="succeeded",
            trace_ids=[f"trace/{index}"],
            artifact_sha256=f"{index:064x}"[-64:],
        )
        for index, task in enumerate(plan.tasks, 1)
    ]
    seal = seal_complete_batch(plan, receipts)
    assert seal.aggregate_metrics_unlocked is True
    assert seal.task_count == len(plan.tasks)

    failed_cases = set(plan.held_out_case_ids[:5])
    corrupted = [
        receipt.model_copy(
            update={
                "status": "failed",
                "trace_ids": [],
                "artifact_sha256": None,
                "error": "persistent provider failure",
            }
        )
        if next(task for task in plan.tasks if task.task_id == receipt.task_id).case_id
        in failed_cases
        else receipt
        for receipt in receipts
    ]
    with pytest.raises(ValueError, match="more than five percent"):
        seal_complete_batch(plan, corrupted)
