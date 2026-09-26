"""Tests for pt/apply_refinement.py — fail-loud delta application."""

from __future__ import annotations

import pytest

from pt.apply_refinement import apply_refinement
from pt.schemas import (
    AddPredictionRefinement,
    CausalEdge,
    Event,
    Evidence,
    ExtractionResult,
    Hypothesis,
    HypothesisSpace,
    MergeSuggestionRefinement,
    NewCausalEdge,
    NewEvidence,
    Prediction,
    ReframeHypothesisRefinement,
    RefinementResult,
    ReinterpretedEvidence,
    SpuriousExtraction,
    SharpenMechanismRefinement,
)


def _extraction() -> ExtractionResult:
    return ExtractionResult(
        summary="s",
        events=[Event(id="evt_a", description="a"), Event(id="evt_b", description="b")],
        evidence=[
            Evidence(id="evi_1", description="d1", source_text="q1", evidence_type="empirical"),
            Evidence(id="evi_2", description="d2", source_text="q2", evidence_type="empirical"),
        ],
        causal_edges=[
            CausalEdge(source_id="evi_2", target_id="evt_a", relationship="informs")
        ],
    )


def _space() -> HypothesisSpace:
    return HypothesisSpace(research_question="rq", hypotheses=[
        Hypothesis(id="h1", description="d", source="text",
                   generation_evidence_ids=["evi_1"], generation_rationale="Corpus-derived fixture.", theoretical_basis="t",
                   causal_mechanism="m", observable_predictions=[]),
    ])


class TestSpuriousRemoval:
    def test_actual_count_and_removal(self):
        ref = RefinementResult(
            spurious_extractions=[SpuriousExtraction(item_id="evi_2", item_type="evidence", reason="x")],
            analyst_notes="",
        )
        ext, _ = apply_refinement(_extraction(), _space(), ref, verbose=False)
        assert {e.id for e in ext.evidence} == {"evi_1"}
        assert ext.causal_edges == []

    def test_removal_prunes_support_references_and_unsupported_edges(self):
        extraction = _extraction()
        extraction.causal_edges = [
            CausalEdge(
                source_id="evt_a",
                target_id="evt_b",
                relationship="supported only by removed evidence",
                support_evidence_ids=["evi_2"],
            ),
            CausalEdge(
                source_id="evt_b",
                target_id="evt_a",
                relationship="retains independent support",
                support_evidence_ids=["evi_1", "evi_2"],
            ),
        ]
        ref = RefinementResult(
            spurious_extractions=[
                SpuriousExtraction(item_id="evi_2", item_type="evidence", reason="x")
            ],
            analyst_notes="",
        )

        ext, _ = apply_refinement(extraction, _space(), ref, verbose=False)

        assert len(ext.causal_edges) == 1
        assert ext.causal_edges[0].relationship == "retains independent support"
        assert ext.causal_edges[0].support_evidence_ids == ["evi_1"]

    def test_unknown_spurious_evidence_fails_loud(self):
        ref = RefinementResult(
            spurious_extractions=[SpuriousExtraction(item_id="evi_ghost", item_type="evidence", reason="x")],
            analyst_notes="",
        )
        with pytest.raises(ValueError, match="spurious evidence ids not found"):
            apply_refinement(_extraction(), _space(), ref, verbose=False)


class TestReinterpretation:
    def test_unknown_target_fails_loud(self):
        ref = RefinementResult(
            reinterpreted_evidence=[ReinterpretedEvidence(
                evidence_id="evi_ghost", original_type="empirical",
                new_type="interpretive", reinterpretation="r")],
            analyst_notes="",
        )
        with pytest.raises(ValueError, match="unknown evidence id 'evi_ghost'"):
            apply_refinement(_extraction(), _space(), ref, verbose=False)

    def test_spurious_removed_target_is_noop(self):
        ref = RefinementResult(
            spurious_extractions=[SpuriousExtraction(item_id="evi_2", item_type="evidence", reason="x")],
            reinterpreted_evidence=[ReinterpretedEvidence(
                evidence_id="evi_2", original_type="empirical",
                new_type="interpretive", reinterpretation="r")],
            analyst_notes="",
        )
        ext, _ = apply_refinement(_extraction(), _space(), ref, verbose=False)
        assert "evi_2" not in {e.id for e in ext.evidence}


class TestNewCausalEdges:
    def test_unknown_endpoint_fails_loud(self):
        ref = RefinementResult(
            new_causal_edges=[NewCausalEdge(source_id="evt_a", target_id="evt_ghost",
                                            relationship="led to", source_text_support="q")],
            analyst_notes="",
        )
        with pytest.raises(ValueError, match="endpoint 'evt_ghost' is not a known node"):
            apply_refinement(_extraction(), _space(), ref, verbose=False)

    def test_valid_endpoints_accepted(self):
        ref = RefinementResult(
            new_causal_edges=[NewCausalEdge(
                source_id="evt_a",
                target_id="evt_b",
                relationship="led to",
                source_text_support="Source A records that event A led to event B.",
                support_source_id="source_a",
                support_source_span_id="span_c01_001",
                support_quote="event A led to event B",
            )],
            analyst_notes="",
        )
        ext, _ = apply_refinement(_extraction(), _space(), ref, verbose=False)
        added = next(
            edge
            for edge in ext.causal_edges
            if edge.source_id == "evt_a" and edge.target_id == "evt_b"
        )
        assert added.support_source_id == "source_a"
        assert added.support_source_span_id == "span_c01_001"
        assert added.support_quote == "event A led to event B"
        assert added.source_text_support == (
            "Source A records that event A led to event B."
        )


class TestNewEvidence:
    def test_source_span_lineage_is_preserved(self):
        ref = RefinementResult(
            new_evidence=[
                NewEvidence(
                    id="evi_ref_01",
                    description="new trace",
                    source_text="exact passage",
                    source_id="source_a",
                    source_span_id="span_c00_001",
                    rationale="missed during first reading",
                )
            ],
            analyst_notes="",
        )

        ext, _ = apply_refinement(_extraction(), _space(), ref, verbose=False)

        added = next(item for item in ext.evidence if item.id == "evi_ref_01")
        assert added.source_id == "source_a"
        assert added.source_span_id == "span_c00_001"
        assert added.source_text == "exact passage"


class TestHypothesisRefinement:
    def test_unknown_target_fails_loud(self):
        ref = RefinementResult(
            hypothesis_refinements=[SharpenMechanismRefinement(
                hypothesis_id="h_ghost", refinement_type="sharpen_mechanism",
                description="x", updated_causal_mechanism="m2")],
            analyst_notes="",
        )
        with pytest.raises(ValueError, match="unknown hypothesis id 'h_ghost'"):
            apply_refinement(_extraction(), _space(), ref, verbose=False)

    def test_merge_suggestion_with_synthetic_id_is_advisory(self):
        ref = RefinementResult(
            hypothesis_refinements=[MergeSuggestionRefinement(
                hypothesis_id="h1_h2_merge_suggestion",
                refinement_type="merge_suggestion",
                description="merge h1 and h2 if the mechanisms overlap",
            )],
            analyst_notes="",
        )
        _, hs = apply_refinement(_extraction(), _space(), ref, verbose=False)
        assert hs.hypotheses[0].causal_mechanism == "m"
        assert hs.hypotheses[0].observable_predictions == []

    def test_add_prediction_applies(self):
        ref = RefinementResult(
            hypothesis_refinements=[AddPredictionRefinement(
                hypothesis_id="h1", refinement_type="add_prediction",
                description="adds", new_predictions=[Prediction(id="pred_x", description="p")])],
            analyst_notes="",
        )
        _, hs = apply_refinement(_extraction(), _space(), ref, verbose=False)
        assert len(hs.hypotheses[0].observable_predictions) == 1

    def test_sharpen_applies_complete_mechanism(self):
        ref = RefinementResult(
            hypothesis_refinements=[SharpenMechanismRefinement(
                hypothesis_id="h1",
                refinement_type="sharpen_mechanism",
                description="adds the intervening step",
                updated_causal_mechanism="m2",
            )],
            analyst_notes="",
        )
        _, hs = apply_refinement(_extraction(), _space(), ref, verbose=False)
        assert hs.hypotheses[0].causal_mechanism == "m2"

    def test_reframe_applies_description_and_mechanism(self):
        ref = RefinementResult(
            hypothesis_refinements=[ReframeHypothesisRefinement(
                hypothesis_id="h1",
                refinement_type="reframe",
                description="the prior framing combined distinct processes",
                updated_description="reframed description",
                updated_causal_mechanism="reframed mechanism",
            )],
            analyst_notes="",
        )
        _, hs = apply_refinement(_extraction(), _space(), ref, verbose=False)
        assert hs.hypotheses[0].description == "reframed description"
        assert hs.hypotheses[0].causal_mechanism == "reframed mechanism"

    def test_live_shaped_mixed_refinement_is_rejected(self):
        with pytest.raises(ValueError, match="new_predictions"):
            RefinementResult.model_validate({
                "hypothesis_refinements": [{
                    "hypothesis_id": "h1",
                    "refinement_type": "sharpen_mechanism",
                    "description": "live-shaped invalid mixed operation",
                    "updated_causal_mechanism": "m2",
                    "new_predictions": [{"id": "pred_lost", "description": "lost"}],
                }],
                "analyst_notes": "",
            })

    def test_add_prediction_rejects_empty_delta(self):
        with pytest.raises(ValueError, match="new_predictions"):
            RefinementResult.model_validate({
                "hypothesis_refinements": [{
                    "hypothesis_id": "h1",
                    "refinement_type": "add_prediction",
                    "description": "empty operation",
                    "new_predictions": [],
                }],
                "analyst_notes": "",
            })

    def test_duplicate_prediction_id_fails_loud(self):
        ref = RefinementResult(
            hypothesis_refinements=[AddPredictionRefinement(
                hypothesis_id="h1",
                refinement_type="add_prediction",
                description="duplicates an existing prediction",
                new_predictions=[Prediction(id="pred_x", description="duplicate")],
            )],
            analyst_notes="",
        )
        space = _space()
        space.hypotheses[0].observable_predictions = [
            Prediction(id="pred_x", description="existing")
        ]
        with pytest.raises(ValueError, match="duplicate observable prediction ids"):
            apply_refinement(_extraction(), space, ref, verbose=False)
