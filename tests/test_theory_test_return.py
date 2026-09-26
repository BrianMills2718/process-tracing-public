"""Focused contract checks for publication-aware theory-test returns."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pt.pass_hypothesize import build_hypothesis_generation_view
from pt.schemas import (
    CentralClaimEntailmentReview,
    InferenceDesign,
    ProcessTracingResult,
)
from pt.theory_test_return import (
    TheoryTestReturnInputV1,
    TheoryTestReturnV1,
    build_theory_test_return,
)
from test_export import _export_mechanism_trace, _result_payload


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixture(tmp_path: Path) -> tuple[
    ProcessTracingResult,
    Path,
    Path,
    Path,
    TheoryTestReturnInputV1,
]:
    payload = _result_payload()
    result = ProcessTracingResult.model_validate(payload)
    result.inference_design = InferenceDesign(
        mode="theory_first",
        theory_material_sha256="3" * 64,
        rationale="The proposition and rivals preceded evidence extraction.",
    )
    result.hypothesis_generation_view = build_hypothesis_generation_view(
        result.extraction,
        result.inference_design,
    )
    result.inference_status = "confirmatory_eligible_theory_first"
    result.mechanism_trace = _export_mechanism_trace()
    result.central_claim_review = CentralClaimEntailmentReview.model_validate(
        {
            "status": "blocked",
            "claims": [
                {
                    "claim_id": "claim_1",
                    "target_id": "edge_e1",
                    "claim_text": "The source chronology establishes that planning preceded coercion.",
                    "source_field": "mechanism_unresolved",
                    "disposition": "unsupported",
                    "support_basis": "source_evidence",
                    "evidence_ids": [],
                    "reasoning": "The accepted source documents coercion but not the claimed temporal order.",
                }
            ],
            "overall_assessment": "Publication is blocked by one unsupported temporal claim.",
        }
    )
    result_path = tmp_path / "result_blocked_prepublication.json"
    result_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    central_review_path = tmp_path / "central_claim_review.json"
    central_review_path.write_text(
        result.central_claim_review.model_dump_json(indent=2),
        encoding="utf-8",
    )
    wording = "Military coercion converted a civilian constitutional plan into the Consulate."
    receipt_path = tmp_path / "theory_input_receipt.json"
    receipt_path.write_text(
        json.dumps(
            {
                "schema_version": "pt-theory-input-receipt/1",
                "input_contract_sha256": "1" * 64,
                "producer_revision": "a" * 40,
                "neutral_theory_id": "brumaire-theory",
                "neutral_theory_version": "p1-v1",
                "neutral_theory_sha256": "2" * 64,
                "research_question": "Why did Brumaire produce the Consulate?",
                "proposition_ids": ["P1"],
                "compiled_material_sha256": "3" * 64,
                "compiled_material": f"Reviewed wording: {wording}\n",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    reviewed_input = TheoryTestReturnInputV1.model_validate(
        {
            "return_id": "brumaire-p1-case",
            "analysis_repository_revision": "b" * 40,
            "result_artifact": {
                "artifact_id": "brumaire/result_blocked_prepublication.json",
                "sha256": _sha256(result_path),
            },
            "central_review_artifact": {
                "artifact_id": "brumaire/central_claim_review.json",
                "sha256": _sha256(central_review_path),
            },
            "theory_input_receipt_artifact": {
                "artifact_id": "brumaire/theory_input_receipt.json",
                "sha256": _sha256(receipt_path),
            },
            "target": {
                "repository": "qualitative_coding",
                "revision": "a" * 40,
                "theory_id": "brumaire-theory",
                "theory_version": "p1-v1",
                "theory_sha256": "2" * 64,
                "proposition_id": "P1",
                "authoritative_wording": wording,
                "hypothesis_id": "h2",
            },
            "reviewed_update": {
                "disposition": "retain_unconfirmed",
                "headline": "The bounded case is informative but not publishable yet.",
                "summary": "The exact source documents coercion, while the terminal review blocks the unsupported temporal claim and prevents a stronger theory update.",
                "findings": [
                    {
                        "finding_id": "coercion_observed",
                        "wording": "The accepted source directly documents troops dispersing resistant deputies.",
                        "evidence_ids": ["evi_1"],
                    }
                ],
                "unresolved": [
                    {
                        "question_id": "temporal_order",
                        "wording": "The accepted packet does not establish the claimed temporal ordering.",
                        "mechanism_edge_ids": [result.mechanism_trace.edges[0].edge_id],
                        "rival_pairs": [],
                        "source_gap_labels": [],
                    }
                ],
                "allowed_uses": ["Review the method-owned case appraisal."],
                "excluded_inferences": [
                    "Treat comparative support as a probability of truth."
                ],
            },
        }
    )
    return result, result_path, central_review_path, receipt_path, reviewed_input


def test_build_return_preserves_publication_gate_without_shared_score(
    tmp_path: Path,
) -> None:
    result, result_path, review_path, receipt_path, reviewed_input = _fixture(
        tmp_path
    )

    projection = build_theory_test_return(
        result,
        result_path=result_path,
        central_review_path=review_path,
        theory_input_receipt_path=receipt_path,
        reviewed_input=reviewed_input,
    )
    payload = projection.model_dump(mode="json")
    encoded = json.dumps(payload)

    assert payload["method_appraisal"]["publication_gate"]["status"] == "blocked"
    assert (
        payload["method_appraisal"]["publication_gate"]["public_conclusion_status"]
        == "withheld_pending_repair"
    )
    assert payload["method_appraisal"]["target_status"] == "supported"
    assert payload["theory_update"]["disposition"] == "retain_unconfirmed"
    assert payload["evidence_packet"]["selected_evidence"][0]["source_quote"]
    assert "final_posterior" not in encoded
    assert "probability_of_truth" not in encoded
    assert '"confidence"' not in encoded


def test_blocked_result_rejects_stronger_theory_disposition(tmp_path: Path) -> None:
    result, result_path, review_path, receipt_path, reviewed_input = _fixture(
        tmp_path
    )
    reviewed_input.reviewed_update.disposition = "revision_required"

    with pytest.raises(ValueError, match="blocked publication"):
        build_theory_test_return(
            result,
            result_path=result_path,
            central_review_path=review_path,
            theory_input_receipt_path=receipt_path,
            reviewed_input=reviewed_input,
        )


def test_result_hash_drift_fails_before_projection(tmp_path: Path) -> None:
    result, result_path, review_path, receipt_path, reviewed_input = _fixture(
        tmp_path
    )
    result_path.write_text(result_path.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="sha256 mismatch"):
        build_theory_test_return(
            result,
            result_path=result_path,
            central_review_path=review_path,
            theory_input_receipt_path=receipt_path,
            reviewed_input=reviewed_input,
        )


def test_p5_authentic_return_fixture_preserves_bounded_decision() -> None:
    fixture_path = Path("tests/fixtures/p5_theory_test_return_v1.json")
    payload = TheoryTestReturnV1.model_validate_json(
        fixture_path.read_text(encoding="utf-8")
    )
    encoded = fixture_path.read_text(encoding="utf-8")

    assert payload.result_artifact.sha256 == (
        "7de3e7cf2fdce6c38f7aff78411aa0491da53b3677846b40aa0a9a9d66c0a962"
    )
    assert payload.target.proposition_id == "P5"
    assert payload.target.theory_version == "p5-v1"
    assert payload.method_appraisal.publication_gate.status == "blocked"
    assert payload.method_appraisal.target_status == "indeterminate"
    assert payload.theory_update.disposition == "retain_unconfirmed"
    assert ("h1", "h3") in payload.method_appraisal.rival_pairs_without_discriminators
    assert "final_posterior" not in encoded
    assert '"confidence"' not in encoded
