"""Contract tests for the stable ``pt_export_v1`` producer boundary."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pt.export import (
    ProcessTracingExportV1,
    ProcessTracingExportV2,
    build_export_v1,
    build_export_v2,
    write_export_v1,
)
from pt.bayesian import RESIDUAL_ID
from pt.pass_hypothesize import build_hypothesis_generation_view
from pt.pass_absence_audit import (
    source_silence_audit_context_sha256,
    source_silence_candidate_sha256,
    source_silence_extraction_sha256,
    source_silence_source_scope_sha256,
    source_silence_testing_sha256,
)
from pt.pass_test import _apply_evidence_exclusions
from pt.schemas import (
    InferenceDesign,
    MechanismTraceResult,
    ProcessTracingResult,
    SilenceHypothesisLikelihood,
    SourceSilenceAuditJudgment,
    SourceSilenceAuditResolution,
    SourceSilenceLikelihood,
    SourceSilenceOpportunity,
)
from test_pipeline_integration import (
    _make_accepted_discriminator_resolution,
    _make_mechanism_audit_resolution,
    _make_mechanism_trace,
)


def _export_mechanism_trace() -> MechanismTraceResult:
    """Return the shared connected DAG rebound to this module's compact fixture."""

    trace = _make_mechanism_trace()
    for stage in trace.stages:
        stage.evidence_ids = ["evi_1"]
        stage.hypothesis_ids = ["h1", "h2"]
        stage.prediction_ids = ["pred_2"] if stage.prediction_ids else []
    for edge in trace.edges:
        edge.evidence_ids = ["evi_1"]
        edge.hypothesis_ids = ["h1", "h2"]
    return trace


def _result_payload(*, with_source_packet: bool = True) -> dict[str, object]:
    """Return a minimal internally valid result with one rival pair."""

    payload: dict[str, object] = {
        "source_text_sha256": "a" * 64,
        "extraction": {
            "summary": "A bounded case.",
            "evidence": [
                {
                    "id": "evi_1",
                    "description": "Troops dispersed resistant deputies.",
                    "source_text": "Source B: troops dispersed the deputies.",
                    "source_id": "source_legal",
                    "source_span_id": "span_c01_001",
                    "source_quote": "troops dispersed the deputies",
                    "evidence_type": "empirical",
                    "approximate_date": "1799-11",
                    "source_group": "official legal transition documents",
                    "source_genre": "legal_constitutional",
                    "trace_production_relevance": "direct",
                }
            ],
            "source_spans": [
                {
                    "id": "span_c01_001",
                    "source_text": "Source B: troops dispersed the deputies.",
                    "source_text_sha256": hashlib.sha256(
                        b"Source B: troops dispersed the deputies."
                    ).hexdigest(),
                    "allowed_source_ids": ["source_legal"] if with_source_packet else [],
                    "attribution": (
                        "explicit_marker" if with_source_packet else "unpacketized"
                    ),
                }
            ],
        },
        "hypothesis_space": {
            "research_question": "Why did Brumaire produce the Consulate?",
            "hypotheses": [
                {
                    "id": "h1",
                    "description": "Civilian constitutional revision.",
                    "source": "generated",
                    "generation_evidence_ids": [],
                    "generation_rationale": "An institutional-design rival.",
                    "theoretical_basis": "Elite institutional redesign.",
                    "causal_mechanism": "Civilian planners recruited a military instrument.",
                    "observable_predictions": [
                        {"id": "pred_1", "description": "Civilian planning precedes coercion."}
                    ],
                },
                {
                    "id": "h2",
                    "description": "Bonapartist military conversion.",
                    "source": "generated",
                    "generation_evidence_ids": [],
                    "generation_rationale": "A personalist-seizure rival.",
                    "theoretical_basis": "Personalist seizure.",
                    "causal_mechanism": "Military coercion converted the civilian plot.",
                    "observable_predictions": [
                        {"id": "pred_2", "description": "Troops determine the outcome."}
                    ],
                },
            ],
        },
        "prior_specification": {
            "method": "uniform",
            "weights": {"h1": 1.0, "h2": 1.0},
            "rationale": "Equal prior weights with no evidentiary inputs.",
            "evidence_ids": [],
            "external_source_refs": [],
        },
        "testing": {
            "evidence_likelihoods": [
                {
                    "evidence_id": "evi_1",
                    "hypothesis_likelihoods": [
                        {
                            "hypothesis_id": "h1",
                            "relative_likelihood": 1.0,
                            "diagnostic_type": "hoop",
                        },
                        {
                            "hypothesis_id": "h2",
                            "relative_likelihood": 4.0,
                            "diagnostic_type": "smoking_gun",
                        },
                    ],
                    "relevance": 1.0,
                    "justification": "The coercive trace discriminates the mechanisms.",
                    "prediction_links": [
                        {
                            "hypothesis_id": "h2",
                            "prediction_id": "pred_2",
                            "assessment": "observed",
                            "directness": "direct",
                            "reasoning": "The coercive trace directly observes the military prediction.",
                        }
                    ],
                }
            ]
        },
        "absence": {
            "evaluations": [
                {
                    "hypothesis_id": "h1",
                    "prediction_id": "pred_1",
                    "missing_evidence": "Direct civilian planning correspondence.",
                    "reasoning": "The current packet does not contain private correspondence.",
                    "severity": "notable",
                    "would_be_extractable": False,
                    "expected_source_genre": "primary_document",
                    "expected_source_location": "Sieyes correspondence",
                }
            ]
        },
        "bayesian": {
            "posteriors": [
                {
                    "hypothesis_id": "h2",
                    "prior": 0.5,
                    "updates": [],
                    "final_posterior": 0.8,
                    "robustness": "robust",
                    "top_drivers": ["evi_1"],
                },
                {
                    "hypothesis_id": "h1",
                    "prior": 0.5,
                    "updates": [],
                    "final_posterior": 0.2,
                    "robustness": "fragile",
                    "top_drivers": ["evi_1"],
                },
            ],
            "ranking": ["h2", "h1"],
            "sensitivity": [
                {
                    "hypothesis_id": "h2",
                    "baseline_posterior": 0.8,
                    "posterior_low": 0.65,
                    "posterior_high": 0.9,
                    "rank_stable": True,
                }
            ],
        },
        "synthesis": {
            "verdicts": [
                {
                    "hypothesis_id": "h2",
                    "status": "supported",
                    "key_evidence_for": ["evi_1"],
                    "key_evidence_against": [],
                    "reasoning": "The coercive trace favors military conversion.",
                    "steelman": "Civilian initiation still shaped the available path.",
                    "posterior_robustness": "robust",
                }
            ],
            "comparative_analysis": "Military conversion receives greater comparative support.",
            "analytical_narrative": "The packet supports a bounded comparative inference.",
            "limitations": ["The packet lacks direct private correspondence."],
            "suggested_further_tests": ["Acquire correspondence."],
            "rank_stability": "stable",
        },
        "partition_audit": {
            "research_question_adequate": True,
            "rival_pairs": [
                {
                    "h1_id": "h1",
                    "h2_id": "h2",
                    "overlap_concern": False,
                    "complementary_concern": False,
                    "absorptive_concern": False,
                    "prediction_contrasts": [
                        {
                            "h1_prediction_id": "pred_1",
                            "h2_prediction_id": "pred_2",
                            "contrast_dimension": "mechanism",
                            "reasoning": "Civilian precedence and military determination are opposed.",
                        }
                    ],
                    "discriminator_count": 1,
                    "concern_detail": "",
                }
            ],
            "hypotheses_flagged": [],
            "overall_quality": "adequate",
            "cap_applied": False,
            "decision_blockers": [],
            "summary": "The bounded rivals are distinguishable.",
        },
        "diagnostic_matrix": {
            "rival_pair_diagnostics": [],
            "pairs_without_discriminators": [],
            "grade_cap_applied": False,
        },
    }
    payload["partition_resolution"] = {
        "status": "accepted",
        "attempts": [
            {
                "attempt": 1,
                "action": "initial_audit",
                "hypothesis_space": payload["hypothesis_space"],
                "audit": payload["partition_audit"],
            }
        ],
        "final_audit": payload["partition_audit"],
    }
    if with_source_packet:
        payload["source_packet"] = {
            "case_name": "18 Brumaire",
            "research_question": "Why did Brumaire produce the Consulate?",
            "focal_window": "1799-10 to 1799-12",
            "outcome": "The Consulate",
            "source_count": 2,
            "source_groups": ["official legal transition documents", "private correspondence"],
            "source_kinds": ["primary legal text", "private correspondence"],
            "date_coverage": ["1799"],
            "known_gap_count": 1,
            "high_priority_gap_count": 1,
            "high_priority_gaps": ["Private correspondence"],
            "unresolved_high_priority_gap_count": 1,
            "pre_specified_test_count": 2,
            "limitations": ["Private correspondence remains unresolved."],
            "source_packet_path": "docs/source_packets/18_BRUMAIRE_SOURCE_PACKET.json",
        }
        payload["source_coverage"] = {
            "source_count": 2,
            "sources_with_input_markers": 2,
            "sources_with_evidence": 1,
            "evidence_count": 1,
            "assigned_evidence_count": 1,
            "unassigned_evidence_ids": [],
            "missing_source_ids": [],
            "input_only_source_ids": ["source_private"],
            "unconfigured_source_ids": [],
            "items": [
                {
                    "source_id": "source_legal",
                    "title": "Brumaire Decree",
                    "source_group": "official legal transition documents",
                    "source_kind": "primary legal text",
                    "text_markers": ["Source B"],
                    "input_marker_hits": 1,
                    "evidence_ids": ["evi_1"],
                    "evidence_count": 1,
                    "covered_in_input": True,
                    "covered_in_evidence": True,
                    "status": "covered",
                },
                {
                    "source_id": "source_private",
                    "title": "Private correspondence",
                    "source_group": "private correspondence",
                    "source_kind": "private correspondence",
                    "text_markers": ["Source F"],
                    "input_marker_hits": 1,
                    "evidence_ids": [],
                    "evidence_count": 0,
                    "covered_in_input": True,
                    "covered_in_evidence": False,
                    "status": "input_only",
                },
            ],
        }
    return payload


@pytest.fixture
def internal_artifact(tmp_path: Path) -> tuple[ProcessTracingResult, Path, Path]:
    """Persist one exact internal result/report pair for provenance tests."""

    result = ProcessTracingResult.model_validate(_result_payload())
    result_path = tmp_path / "result.json"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    report_path = tmp_path / "report.html"
    report_path.write_text("<html>bounded report</html>\n", encoding="utf-8")
    return result, result_path, report_path


def _build(
    result: ProcessTracingResult,
    result_path: Path,
    report_path: Path | None,
) -> ProcessTracingExportV1:
    """Build a deterministic export for test assertions."""

    return build_export_v1(
        result,
        result_path=result_path,
        report_path=report_path,
        created_at=datetime(2026, 7, 15, tzinfo=UTC),
        export_command="python -m pt.export result.json --output pt_export_v1.json",
        producer_commit="b" * 40,
    )


def _build_v2(
    result: ProcessTracingResult,
    result_path: Path,
    report_path: Path | None,
) -> ProcessTracingExportV2:
    """Build the current export from an exact persisted artifact."""

    return build_export_v2(
        result,
        result_path=result_path,
        report_path=report_path,
        created_at=datetime(2026, 7, 15, tzinfo=UTC),
        export_command="python -m pt.export result.json --output pt_export_v2.json",
        producer_commit="b" * 40,
    )


def test_export_v1_preserves_source_scope_and_claim_limits(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """Source coverage and unresolved gaps remain visible as claim caps."""

    result, result_path, report_path = internal_artifact
    export = _build(result, result_path, report_path)

    assert export.source_scope.packet is not None
    assert export.source_scope.packet.case_name == "18 Brumaire"
    assert export.source_scope.coverage is not None
    assert export.source_scope.coverage.input_only_source_ids == ["source_private"]
    assert any("high-priority source gap(s) remain unresolved" in item for item in export.source_scope.claim_limits)
    assert any("absent from extracted evidence" in item for item in export.source_scope.claim_limits)


def test_export_v1_labels_comparative_support_not_confidence(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """The public vocabulary preserves comparative support semantics."""

    result, result_path, report_path = internal_artifact
    payload = _build(result, result_path, report_path).model_dump(mode="json")
    encoded = json.dumps(payload)

    assert payload["comparative_support"][0]["comparative_support_weight"] == 0.8
    assert "confidence" not in encoded
    assert "probability_of_truth" not in encoded


def test_export_v2_replays_confirmatory_support_under_named_policy(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """V2 exposes current headline custody while V1 remains frozen."""

    result, result_path, report_path = internal_artifact
    result.inference_design = InferenceDesign(
        mode="theory_first",
        theory_material_sha256="c" * 64,
        rationale="Rivals were specified from theory before corpus exposure.",
    )
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "confirmatory_eligible_theory_first"
    result.testing.evidence_likelihoods[0].hypothesis_likelihoods[1].relative_likelihood = 9.0
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    export = _build_v2(result, result_path, report_path)

    assert export.likelihood_policy is not None
    assert export.likelihood_policy.policy_id == "uncapped_continuous_relevance"
    assert export.likelihood_policy.binding_headline is True
    assert export.policy_sensitivity is not None
    assert [item.policy_id for item in export.policy_sensitivity.scenarios] == [
        "legacy_general_20_1",
        "legacy_type_specific_5_1_20_1",
        "legacy_floor_0_4_and_type_caps",
    ]
    assert result.bayesian.likelihood_policy is None
    assert export.comparative_support[0].hypothesis_id == "h2"
    assert export.comparative_support[0].comparative_support_weight != 0.8
    assert export.comparative_conclusion.public_headline_eligible is False
    assert "label-invariance smoke" in export.comparative_conclusion.public_headline_reason
    assert export.verdicts == []
    assert any("verdict prose was withheld" in item for item in export.limitations)


def test_export_v1_summarizes_hypotheses_verdicts_and_absence(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """Method-native hypotheses, qualitative absences, and verdicts survive."""

    result, result_path, report_path = internal_artifact
    export = _build(result, result_path, report_path)

    assert [item.hypothesis_id for item in export.hypotheses] == ["h1", "h2"]
    assert export.absence_findings[0].severity == "notable"
    assert export.verdicts[0].status == "supported"
    assert export.verdicts[0].steelman
    assert export.hypotheses[0].generation_rationale


def test_export_v2_exposes_audited_source_silence_sensitivity(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    result, result_path, report_path = internal_artifact
    finding = SourceSilenceLikelihood(
        finding_id="absence_pred_1",
        hypothesis_id="h1",
        prediction_id="pred_1",
        missingness_state="source_silence",
        query_evidence_ids_checked=["evi_1"],
        source_opportunities=[
            SourceSilenceOpportunity(
                source_id="source_legal",
                trace_if_true_observability=0.9,
                false_assertion_probability=0.05,
                reasoning="The admitted formal record should carry this procedural trace.",
            )
        ],
        hypothesis_likelihoods=[
            SilenceHypothesisLikelihood(
                hypothesis_id="h1",
                source_silence_probability=0.2,
                reasoning="Civilian revision strongly predicts the missing formal trace.",
            ),
            SilenceHypothesisLikelihood(
                hypothesis_id="h2",
                source_silence_probability=0.8,
                reasoning="Military conversion does not require that formal trace.",
            ),
        ],
        dependence_group="formal-trace:source_legal",
    )
    result.absence.source_silence_likelihoods = [finding]
    extraction_sha256 = source_silence_extraction_sha256(result.extraction)
    source_scope_sha256 = source_silence_source_scope_sha256(
        "Admitted legal-record source scope."
    )
    result.absence.source_silence_audit_resolution = SourceSilenceAuditResolution(
        candidate_sha256=source_silence_candidate_sha256(result.absence),
        testing_sha256=source_silence_testing_sha256(result.testing),
        extraction_sha256=extraction_sha256,
        source_scope_sha256=source_scope_sha256,
        audit_context_sha256=source_silence_audit_context_sha256(
            result.absence,
            testing=result.testing,
            extraction_sha256=extraction_sha256,
            source_scope_sha256=source_scope_sha256,
            inference_mode="theory_first",
            hypothesis_ids=["h1", "h2"],
            evidence_ids=["evi_1"],
            source_ids=["source_legal"],
        ),
        inference_mode="theory_first",
        hypothesis_ids=["h1", "h2"],
        evidence_ids=["evi_1"],
        admitted_source_ids=["source_legal"],
        reviewer_model="independent-reviewer",
        judgments=[
            SourceSilenceAuditJudgment(
                finding_id=finding.finding_id,
                accepted=True,
                missingness_state="source_silence",
                query_complete=True,
                source_opportunity_supported=True,
                vector_direction_supported=True,
                vector_magnitude_supported=True,
                reasoning="The complete source-silence vector passes independent review.",
            )
        ],
    )
    baseline = result.bayesian.model_copy(deep=True)
    for posterior in baseline.posteriors:
        posterior.final_posterior = 0.3 if posterior.hypothesis_id == "h1" else 0.7
    result.absence.no_absence_bayesian = baseline
    result.inference_design = InferenceDesign(
        mode="theory_first",
        theory_material_sha256="c" * 64,
        rationale="Rivals were specified from theory before corpus exposure.",
    )
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "confirmatory_eligible_theory_first"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    export = _build_v2(result, result_path, report_path)

    sensitivity = export.source_silence_sensitivity
    assert sensitivity is not None
    assert sensitivity.findings[0].source_silence_probabilities == {
        "h1": 0.2,
        "h2": 0.8,
    }
    assert sensitivity.no_absence_comparative_support["h1"] == 0.3
    assert sensitivity.with_absence_comparative_support["h1"] == 0.2
    assert sensitivity.max_absolute_support_shift == pytest.approx(0.1)

    result.inference_design = InferenceDesign(
        mode="exploratory_full_corpus",
        rationale="The full corpus was visible during hypothesis formulation.",
    )
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "exploratory_post_selection"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    exploratory_export = _build_v2(result, result_path, report_path)

    assert exploratory_export.source_silence_sensitivity is None


def test_export_v1_preserves_prediction_contrast_and_evidence_lineage(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """Consumers can inspect the exact prediction contract behind a discriminator."""

    result, result_path, report_path = internal_artifact
    result.discriminator_audit_resolution = _make_accepted_discriminator_resolution(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.partition_audit,
    )
    result.mechanism_trace = _export_mechanism_trace()
    result.mechanism_audit_resolution = _make_mechanism_audit_resolution(
        result.mechanism_trace
    )
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    export = _build(result, result_path, report_path)

    assert export.methodology_integrity.partition_resolution is not None
    contrast = (
        export.methodology_integrity.partition_resolution.final_audit
        .rival_pairs[0]
        .prediction_contrasts[0]
    )
    assert contrast.h1_prediction_id == "pred_1"
    assert contrast.h2_prediction_id == "pred_2"
    assert contrast.contrast_dimension == "mechanism"
    assert export.evidence[0].prediction_links[0].prediction_id == "pred_2"
    assert export.evidence[0].prediction_links[0].directness == "direct"
    semantic_resolution = export.methodology_integrity.discriminator_audit_resolution
    assert semantic_resolution is not None
    candidate = semantic_resolution.final_audit.candidates[0]
    assert candidate.evidence_source_text == "Source B: troops dispersed the deputies."
    assert candidate.raw_likelihood_ratio == 4.0
    assert semantic_resolution.final_audit.judgments[0].disposition == "accepted"


def test_export_v2_exposes_verified_methodology_controls(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """The public seam preserves enough provenance to audit the inference contract."""

    result, result_path, report_path = internal_artifact
    result.inference_design = InferenceDesign(mode="exploratory_full_corpus")
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "exploratory_post_selection"
    for hypothesis in result.hypothesis_space.hypotheses:
        hypothesis.generation_evidence_ids = ["evi_1"]
    result.partition_resolution.attempts[-1].hypothesis_space = (
        result.hypothesis_space.model_copy(deep=True)
    )
    result.testing = _apply_evidence_exclusions(
        result.testing,
        result.hypothesis_space,
        result.prior_specification.evidence_ids,
    )
    result.discriminator_audit_resolution = _make_accepted_discriminator_resolution(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.partition_audit,
    )
    result.mechanism_trace = _export_mechanism_trace()
    result.mechanism_audit_resolution = _make_mechanism_audit_resolution(
        result.mechanism_trace
    )
    result.synthesis.verdicts[0].status = "indeterminate"
    result.synthesis.verdicts[0].reasoning = (
        "The only moderate discriminator was used to formulate a hypothesis and is "
        "therefore excluded from positive-support inference."
    )
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    export = _build_v2(result, result_path, report_path)
    integrity = export.methodology_integrity

    assert integrity.status == "verified"
    assert integrity.incomplete_reasons == []
    assert integrity.partition_resolution is not None
    assert integrity.partition_resolution.status == "accepted"
    assert integrity.discriminator_audit_resolution is not None
    assert integrity.discriminator_audit_resolution.status == "accepted"
    assert integrity.prior_specification is not None
    assert integrity.prior_specification.method == "uniform"
    assert integrity.evidence_exclusions[0].evidence_id == "evi_1"
    assert integrity.evidence_exclusions[0].reasons == ["hypothesis_generation"]
    assert export.inference_provenance.visible_evidence_ids == ["evi_1"]
    assert export.inference_provenance.status == "exploratory_post_selection"
    assert export.comparative_support == []
    assert export.verdicts == []
    assert any("neutralized update" in item for item in export.limitations)
    assert integrity.source_spans[0].source_span_id == "span_c01_001"
    assert integrity.source_spans[0].source_text_sha256 == hashlib.sha256(
        b"Source B: troops dispersed the deputies."
    ).hexdigest()


def test_export_v2_preserves_same_case_reuse_and_v1_refuses_it(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    result, result_path, report_path = internal_artifact
    result.inference_design = InferenceDesign(
        mode="theory_first",
        theory_material_sha256="c" * 64,
        theory_evidence_relationship="same_case_reuse",
        rationale="The frozen theory originated in earlier analysis of this case.",
    )
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "exploratory_post_selection"
    result.post_selection_evidence_ids = ["evi_1"]
    for hypothesis in result.hypothesis_space.hypotheses:
        hypothesis.source = "generated"
        hypothesis.generation_evidence_ids = []
    result.partition_resolution.attempts[-1].hypothesis_space = (
        result.hypothesis_space.model_copy(deep=True)
    )
    result.testing = _apply_evidence_exclusions(
        result.testing,
        result.hypothesis_space,
        result.prior_specification.evidence_ids,
        result.post_selection_evidence_ids,
        "same_case_theory_reuse",
    )
    result.discriminator_audit_resolution = _make_accepted_discriminator_resolution(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.partition_audit,
    )
    result.synthesis.verdicts[0].status = "indeterminate"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    export = _build_v2(result, result_path, report_path)

    assert export.inference_provenance.status == "exploratory_post_selection"
    assert export.comparative_support == []
    assert export.verdicts == []
    assert export.methodology_integrity.evidence_exclusions[0].reasons == [
        "same_case_theory_reuse"
    ]
    with pytest.raises(ValueError, match="post-selection evidence exclusions"):
        _build(result, result_path, report_path)
    result.testing.evidence_exclusions[0].reasons = ["post_selection_refinement"]
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    corrupt_export = _build_v2(result, result_path, report_path)
    assert corrupt_export.methodology_integrity.status == "legacy_incomplete"
    assert any(
        "exclusion reasons mismatch" in item
        for item in corrupt_export.methodology_integrity.incomplete_reasons
    )


def test_export_v1_labels_legacy_methodology_without_inventing_compliance(
    tmp_path: Path,
) -> None:
    """Missing integrity metadata remains exportable but cannot appear verified."""

    payload = _result_payload()
    payload.pop("prior_specification")
    payload.pop("partition_resolution")
    result = ProcessTracingResult.model_validate(payload)
    result_path = tmp_path / "result.json"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    integrity = _build(result, result_path, None).methodology_integrity

    assert integrity.status == "legacy_incomplete"
    assert any("partition resolution is missing" in item for item in integrity.incomplete_reasons)
    assert any("prior specification is missing" in item for item in integrity.incomplete_reasons)


def test_export_v1_rejects_uncalibrated_strong_verdict(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    result, result_path, report_path = internal_artifact
    result.synthesis.verdicts[0].status = "strongly_supported"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    integrity = _build(result, result_path, report_path).methodology_integrity

    assert integrity.status == "legacy_incomplete"
    assert any(
        "requires calibration to supported" in reason
        for reason in integrity.incomplete_reasons
    )


def test_export_v1_materializes_ranked_residual_hypothesis(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """The Bayesian residual remains inspectable rather than becoming a dangling support ID."""

    result, result_path, report_path = internal_artifact
    residual = {
        "hypothesis_id": RESIDUAL_ID,
        "prior": 0.1,
        "updates": [],
        "final_posterior": 0.1,
        "robustness": "fragile",
        "top_drivers": [],
    }
    result.bayesian.posteriors.append(type(result.bayesian.posteriors[0]).model_validate(residual))
    result.bayesian.ranking.append(RESIDUAL_ID)
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    export = _build(result, result_path, report_path)

    hypothesis_ids = {item.hypothesis_id for item in export.hypotheses}
    support_ids = {item.hypothesis_id for item in export.comparative_support}
    assert hypothesis_ids == support_ids
    residual_export = next(
        item for item in export.hypotheses if item.hypothesis_id == RESIDUAL_ID
    )
    assert residual_export.is_residual is True
    assert residual_export.observable_predictions == []


def test_export_v1_rejects_unknown_ranked_hypothesis(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """A noncanonical dangling Bayesian hypothesis fails loudly at the boundary."""

    result, result_path, report_path = internal_artifact
    unknown = {
        "hypothesis_id": "unknown_hypothesis",
        "prior": 0.1,
        "updates": [],
        "final_posterior": 0.1,
        "robustness": "fragile",
        "top_drivers": [],
    }
    result.bayesian.posteriors.append(type(result.bayesian.posteriors[0]).model_validate(unknown))
    result.bayesian.ranking.append("unknown_hypothesis")
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    with pytest.raises(ValueError, match="absent from the declared or residual"):
        _build(result, result_path, report_path)


def test_export_v1_rejects_declared_hypothesis_missing_from_ranking(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """Every exported declared hypothesis must have one comparative-support row."""

    result, result_path, report_path = internal_artifact
    result.bayesian.ranking.remove("h1")
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    with pytest.raises(ValueError, match="absent from the comparative-support ranking"):
        _build(result, result_path, report_path)


def test_export_v1_rejects_in_memory_result_that_differs_from_hashed_artifact(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """The reusable builder cannot hash one artifact while exporting another."""

    result, result_path, report_path = internal_artifact
    result.synthesis.limitations.append("Mutation not present in result.json")

    with pytest.raises(ValueError, match="does not match the exact result_path"):
        _build(result, result_path, report_path)


def test_export_v1_does_not_export_raw_testing_matrix(
    internal_artifact: tuple[ProcessTracingResult, Path, Path],
) -> None:
    """Likelihood vectors and the internal testing object stay private."""

    result, result_path, report_path = internal_artifact
    payload = _build(result, result_path, report_path).model_dump(mode="json")

    assert "testing" not in payload
    assert "evidence_likelihoods" not in json.dumps(payload)
    assert "relative_likelihood" not in json.dumps(payload)


def test_export_cli_writes_valid_json_with_hashes(
    internal_artifact: tuple[ProcessTracingResult, Path, Path], tmp_path: Path
) -> None:
    """The agent-drivable CLI validates input and binds both exact artifacts."""

    _result, result_path, report_path = internal_artifact
    output_path = tmp_path / "pt_export_v1.json"
    env = dict(
        os.environ,
        PYTHONPATH=os.pathsep.join(
            filter(None, [str(Path.cwd()), os.environ.get("PYTHONPATH")])
        ),
    )
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pt.export",
            str(result_path),
            "--report",
            str(report_path),
            "--output",
            str(output_path),
            "--schema-version",
            "v1",
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )

    assert completed.returncode == 0, completed.stderr
    export = ProcessTracingExportV1.model_validate_json(output_path.read_text(encoding="utf-8"))
    assert export.artifact_provenance.result_json_sha256 == hashlib.sha256(
        result_path.read_bytes()
    ).hexdigest()
    assert export.artifact_provenance.report_html_sha256 == hashlib.sha256(
        report_path.read_bytes()
    ).hexdigest()


def test_export_cli_defaults_to_v2(
    internal_artifact: tuple[ProcessTracingResult, Path, Path], tmp_path: Path
) -> None:
    """Omitting the version flag selects the current exposure-aware contract."""

    result, result_path, report_path = internal_artifact
    result.inference_design = InferenceDesign(mode="exploratory_full_corpus")
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "exploratory_post_selection"
    for hypothesis in result.hypothesis_space.hypotheses:
        hypothesis.generation_evidence_ids = ["evi_1"]
    result.partition_resolution.attempts[-1].hypothesis_space = (
        result.hypothesis_space.model_copy(deep=True)
    )
    result.testing = _apply_evidence_exclusions(
        result.testing,
        result.hypothesis_space,
        result.prior_specification.evidence_ids,
    )
    result.discriminator_audit_resolution = _make_accepted_discriminator_resolution(
        result.extraction,
        result.hypothesis_space,
        result.testing,
        result.partition_audit,
    )
    result.synthesis.verdicts[0].status = "indeterminate"
    result.synthesis.verdicts[0].reasoning = (
        "Generation-visible evidence is excluded from positive-support inference."
    )
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    output_path = tmp_path / "pt_export_v2.json"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pt.export",
            str(result_path),
            "--report",
            str(report_path),
            "--output",
            str(output_path),
        ],
        check=False,
        capture_output=True,
        text=True,
        env=dict(
            os.environ,
            PYTHONPATH=os.pathsep.join(
                filter(None, [str(Path.cwd()), os.environ.get("PYTHONPATH")])
            ),
        ),
    )

    assert completed.returncode == 0, completed.stderr
    export = ProcessTracingExportV2.model_validate_json(
        output_path.read_text(encoding="utf-8")
    )
    assert export.schema_version == "pt_export_v2"
    assert export.inference_provenance.status == "exploratory_post_selection"
    assert export.comparative_support == []
    assert export.comparative_conclusion.status == "not_available"
    assert export.comparative_conclusion.leading_hypothesis_ids == []
    assert export.comparative_conclusion.public_headline_eligible is False
    assert "does not license normalized comparative support" in (
        export.comparative_conclusion.public_headline_reason
    )


def test_export_v1_no_source_packet_has_explicit_limitation(tmp_path: Path) -> None:
    """A legacy no-packet result remains exportable only with an explicit cap."""

    result = ProcessTracingResult.model_validate(_result_payload(with_source_packet=False))
    result_path = tmp_path / "result.json"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    export = _build(result, result_path, None)

    assert export.source_scope.packet is None
    assert export.source_scope.coverage is None
    assert any("No source packet" in item for item in export.source_scope.claim_limits)
    assert any("Source coverage was not computed" in item for item in export.limitations)


def test_export_requires_source_text_identity(tmp_path: Path) -> None:
    """Hash-only provenance cannot be invented when the internal result omitted it."""

    payload = _result_payload()
    payload["source_text_sha256"] = None
    result = ProcessTracingResult.model_validate(payload)
    result_path = tmp_path / "result.json"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    with pytest.raises(ValueError, match="source_text_sha256"):
        _build(result, result_path, None)


def test_export_writer_is_deterministic(
    internal_artifact: tuple[ProcessTracingResult, Path, Path], tmp_path: Path
) -> None:
    """Identical typed input produces byte-identical public JSON."""

    result, result_path, report_path = internal_artifact
    export = _build(result, result_path, report_path)
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    write_export_v1(export, first)
    write_export_v1(export, second)

    assert first.read_bytes() == second.read_bytes()


def test_export_writer_refuses_implicit_overwrite(
    internal_artifact: tuple[ProcessTracingResult, Path, Path], tmp_path: Path
) -> None:
    """Existing public artifacts require an explicit replacement decision."""

    result, result_path, report_path = internal_artifact
    export = _build(result, result_path, report_path)
    output = tmp_path / "pt_export_v1.json"
    write_export_v1(export, output)

    with pytest.raises(FileExistsError, match="already exists"):
        write_export_v1(export, output)

    write_export_v1(export, output, overwrite=True)
