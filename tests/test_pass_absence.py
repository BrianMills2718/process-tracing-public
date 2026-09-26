"""Deterministic unit tests for pass_absence."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from pt.bayesian import RELEVANCE_GATE
from pt.pass_absence import (
    _bounded_absence_evidence_json,
    _build_testing_summary,
    run_absence,
)
from pt.schemas import (
    AbsenceEvaluation,
    AbsenceResponse,
    AbsenceResult,
    Evidence,
    EvidenceLikelihood,
    ExtractionResult,
    Hypothesis,
    HypothesisLikelihood,
    HypothesisSpace,
    Prediction,
    TestingResult,
)


def _make_item(eid: str, relevance: float) -> EvidenceLikelihood:
    return EvidenceLikelihood(
        evidence_id=eid,
        relevance=relevance,
        justification="test",
        hypothesis_likelihoods=[
            HypothesisLikelihood(
                hypothesis_id="h1",
                relative_likelihood=1.0,
                diagnostic_type="straw_in_the_wind",
            ),
        ],
    )


def _testing(*items: EvidenceLikelihood) -> TestingResult:
    return TestingResult(
        evidence_likelihoods=list(items),
        dependence_clusters=[],
    )


class TestBuildTestingSummary:
    def test_includes_every_positive_relevance_item(self):
        """Continuous relevance admits every positive item and excludes exact zero."""
        testing = _testing(
            _make_item("e_zero", RELEVANCE_GATE),
            _make_item("e_above", 0.7),
            _make_item("e_small", 0.01),
        )
        summary = _build_testing_summary(testing)
        assert "e_zero" not in summary["substantive_evidence_ids"]
        assert "e_above" in summary["substantive_evidence_ids"]
        assert "e_small" in summary["substantive_evidence_ids"]

    def test_only_exact_zero_is_excluded(self):
        testing = _testing(
            _make_item("e_low", 0.0),
            _make_item("e_just_below", 0.39),
        )
        summary = _build_testing_summary(testing)
        assert summary["substantive_evidence_ids"] == ["e_just_below"]

    def test_threshold_matches_bayesian_gate(self):
        """The substantive threshold must match the Bayesian uninformative gate exactly.

        This prevents false-positive absence findings for items that do contribute
        to the Bayesian update (relevance between gate and the old 0.6 threshold).
        """
        # Any positive item contributes to the Bayesian update and must appear.
        testing = _testing(_make_item("e_mid", 0.5))
        summary = _build_testing_summary(testing)
        assert "e_mid" in summary["substantive_evidence_ids"], (
            "Item with relevance=0.5 contributed to Bayesian update but was excluded "
            "from absence evaluator's substantive list (threshold mismatch bug)."
        )

    def test_result_is_sorted(self):
        """Substantive evidence IDs are returned in sorted order."""
        testing = _testing(
            _make_item("z_last", 0.9),
            _make_item("a_first", 0.9),
            _make_item("m_mid", 0.9),
        )
        summary = _build_testing_summary(testing)
        assert summary["substantive_evidence_ids"] == ["a_first", "m_mid", "z_last"]


def _absence_inputs() -> tuple[ExtractionResult, HypothesisSpace, TestingResult]:
    extraction = ExtractionResult(
        summary="A mixed packet of legal texts and secondary analysis.",
        evidence=[
            Evidence(
                id="e1",
                description="The constitution concentrated appointment authority.",
                source_text="The First Consul appoints and dismisses.",
                source_genre="legal_constitutional",
            )
        ],
    )
    hypotheses = HypothesisSpace(
        research_question="Why did the settlement concentrate executive authority?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="Coercive conversion determined the settlement.",
                source="generated",
                generation_rationale="A rival mechanism fixture.",
                theoretical_basis="Coercive bargaining.",
                causal_mechanism="Force shifted constitutional bargaining power.",
                observable_predictions=[
                    Prediction(
                        id="p1",
                        description="Drafts should change after coercive intervention.",
                    )
                ],
            )
        ],
    )
    testing = _testing(_make_item("e1", 0.8))
    return extraction, hypotheses, testing


def test_absence_prompt_receives_exact_accepted_source_scope():
    extraction, hypotheses, testing = _absence_inputs()
    captured: list[str] = []

    def fake_call(prompt, response_model, **kwargs):
        captured.append(prompt)
        assert response_model is AbsenceResponse
        response_schema = response_model.model_json_schema()
        assert "absence_adjusted_testing" not in response_schema["properties"]
        assert "no_absence_bayesian" not in response_schema["properties"]
        assert "source_silence_audit_resolution" not in response_schema["properties"]
        return AbsenceResult(evaluations=[])

    with patch("pt.pass_absence.call_llm", side_effect=fake_call):
        run_absence(
            extraction,
            hypotheses,
            testing,
            source_scope_context=(
                "ACCEPTED_SCOPE_TOKEN: legal text is present; parliamentary records "
                "and constitutional drafts are known gaps."
            ),
        )

    assert "ACCEPTED_SCOPE_TOKEN" in captured[0]
    assert "Do not assume it is a Wikipedia article" in captured[0]
    assert "Do not manufacture one finding per hypothesis" in captured[0]
    assert "source silence, never a claim that the event was absent from the world" in captured[0]
    assert "complete rival set rather than penalizing only" in captured[0]
    assert "observation opportunity, not a partial observation" in captured[0]
    assert "separately inspect every admitted source described as" in captured[0]


def test_absence_evidence_transport_preserves_historical_full_payload_when_safe():
    extraction, _, _ = _absence_inputs()

    rendered, compacted = _bounded_absence_evidence_json(extraction)

    assert compacted is False
    assert json.loads(rendered) == [
        item.model_dump(mode="json") for item in extraction.evidence
    ]


def test_absence_evidence_transport_deduplicates_exact_bodies_when_oversized():
    extraction, _, _ = _absence_inputs()
    shared_text = "A complete formal record lists every action. " * 20
    extraction.evidence = [
        Evidence(
            id=f"e{index}",
            description=f"Formal action {index} was recorded.",
            source_text=shared_text,
            source_span_id="span_formal_actions",
            source_quote=f"Formal action {index}",
            source_genre="parliamentary_record",
        )
        for index in range(1, 4)
    ]
    full_size = len(
        json.dumps([item.model_dump() for item in extraction.evidence], indent=2)
    )

    rendered, compacted = _bounded_absence_evidence_json(
        extraction,
        max_chars=full_size - 1,
    )

    assert compacted is True
    payload = json.loads(rendered)
    assert [item["id"] for item in payload["evidence_registry"]] == ["e1", "e2", "e3"]
    assert len(payload["source_text_registry"]) == 1
    assert payload["source_text_registry"][0]["source_text"] == shared_text
    refs = {item["source_text_ref"] for item in payload["evidence_registry"]}
    assert refs == {payload["source_text_registry"][0]["source_text_ref"]}
    assert all("source_text" not in item for item in payload["evidence_registry"])
    assert all("source_quote" not in item for item in payload["evidence_registry"])


def test_absence_evidence_transport_fails_locally_when_compact_still_oversized():
    extraction, _, _ = _absence_inputs()

    with pytest.raises(ValueError, match="hierarchical absence batching is required"):
        _bounded_absence_evidence_json(extraction, max_chars=20)


def test_unextractable_absence_is_mechanically_capped_to_minor():
    extraction, hypotheses, testing = _absence_inputs()
    produced = AbsenceResult(
        evaluations=[
            AbsenceEvaluation(
                hypothesis_id="h1",
                prediction_id="p1",
                missing_evidence="No private draft sequence appears.",
                reasoning="The needed archive is outside the packet.",
                severity="notable",
                would_be_extractable=False,
                expected_source_genre="primary_document",
                expected_source_location="Constitutional drafting archive.",
            )
        ]
    )

    with patch("pt.pass_absence.call_llm", return_value=produced):
        result = run_absence(extraction, hypotheses, testing)

    assert result.evaluations[0].severity == "minor"
    assert "Severity was capped to minor" in result.evaluations[0].reasoning


def test_upstream_prompts_reserve_inferred_silence_for_pass3b():
    prompts_dir = Path(__file__).parents[1] / "pt" / "prompts"
    extraction_prompt = (prompts_dir / "pass1_extract.yaml").read_text(
        encoding="utf-8"
    )
    testing_prompt = (prompts_dir / "pass3_test.yaml").read_text(encoding="utf-8")
    audit_prompt = (prompts_dir / "pass_discriminator_audit.yaml").read_text(
        encoding="utf-8"
    )

    assert "Inferred omission is not a Category 3 fact" in extraction_prompt
    assert "SOURCE SILENCE HAS SEPARATE CUSTODY" in testing_prompt
    assert "Source silence has separate custody" in audit_prompt
    assert "explicitly states that the event did not occur" in audit_prompt
