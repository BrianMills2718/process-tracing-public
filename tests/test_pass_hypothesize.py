"""Tests for pt/pass_hypothesize.py helpers (deterministic, no LLM)."""

from __future__ import annotations

import re
from unittest.mock import patch

import pytest

from pt.pass_hypothesize import (
    _hypothesis_response_model,
    _strip_scaffold_ids,
    build_hypothesis_generation_view,
    require_generation_view_integrity,
    run_hypothesize,
)
from pt.pass_test import _matrix_batch_exclusions, _matrix_corpus_index
from pt.pipeline import run_pipeline
from pt.schemas import (
    Evidence,
    ExtractionResult,
    Hypothesis,
    HypothesisSpace,
    InferenceDesign,
)

_LEAK = re.compile(r"(?:hyp|actor|evt|evi|mech)_")


class TestStripScaffoldIds:
    @pytest.mark.parametrize("text,expected", [
        ("Distress (mech_social_distress) among the poor", "Distress among the poor"),
        ("Robespierre (actor_robespierre) drove it", "Robespierre drove it"),
        ("Varennes (evt_flight_varennes) and Brunswick (evi_brunswick_manifesto)",
         "Varennes and Brunswick"),
        ("Multiple (evt_girondins_arrested, evi_hebert_executed) escalated", "Multiple escalated"),
        ("No ids here, clean.", "No ids here, clean."),
        ("", ""),
    ])
    def test_strips_and_tidies(self, text, expected):
        out = _strip_scaffold_ids(text)
        assert not _LEAK.search(out), f"id leaked through: {out!r}"
        assert out == expected

    def test_bare_token_removed(self):
        assert not _LEAK.search(_strip_scaffold_ids("war radicalized hyp_war_unite the convention"))


def test_theory_lenses_do_not_force_one_hypothesis_each() -> None:
    captured: dict[str, str] = {}
    response = HypothesisSpace(
        research_question="Why did X happen?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="A complete configuration.",
                source="generated",
                generation_rationale="A theory-derived whole-story rival.",
                theoretical_basis="Integrated theory.",
                causal_mechanism="A distinct process.",
                observable_predictions=[],
            )
        ],
    )

    def fake_call(prompt: str, *_args, **_kwargs) -> HypothesisSpace:
        captured["prompt"] = prompt
        return response

    with patch("pt.pass_hypothesize.call_llm", side_effect=fake_call):
        run_hypothesize(
            ExtractionResult(summary="Fixture."),
            theories="Framework A\nFramework B",
            trace_id="theory-lens-contract",
        )

    prompt = captured["prompt"]
    assert "Generate at least one hypothesis from EACH" not in prompt
    assert "do NOT generate one hypothesis per framework" in prompt
    assert "merge lenses" in prompt.lower()


def test_hypothesis_producer_rejects_model_authored_exposure() -> None:
    extraction = ExtractionResult(
        summary="Fixture.",
        evidence=[Evidence(id="evi_known", description="Known trace", source_text="Quote")],
    )
    model = _hypothesis_response_model()
    payload = {
        "research_question": "Why did X happen?",
        "hypotheses": [
            {
                "id": "h1",
                "description": "A complete configuration.",
                "source": "text",
                "generation_evidence_ids": ["evi_invented"],
                "generation_rationale": "Formulated from a corpus trace.",
                "theoretical_basis": "A theory.",
                "causal_mechanism": "A process.",
                "observable_predictions": [],
            }
        ],
    }

    with pytest.raises(Exception, match="generation_evidence_ids"):
        model.model_validate(payload)


def test_repair_producer_schema_rejects_reused_flagged_hypothesis_id() -> None:
    model = _hypothesis_response_model(forbidden_hypothesis_ids={"h_flagged"})
    payload = {
        "research_question": "Why did X happen?",
        "hypotheses": [
            {
                "id": "h_flagged",
                "description": "Cosmetically rewritten factor.",
                "source": "generated",
                "generation_rationale": "Theory-derived.",
                "theoretical_basis": "A theory.",
                "causal_mechanism": "A process.",
                "observable_predictions": [],
            }
        ],
    }

    with pytest.raises(Exception, match="must be merged, removed, or replaced"):
        model.model_validate(payload)

    payload["hypotheses"][0]["id"] = "h_replacement"
    assert model.model_validate(payload).hypotheses[0].id == "h_replacement"


def test_theory_first_prompt_exposes_no_extracted_evidence() -> None:
    captured: dict[str, str] = {}
    extraction = ExtractionResult(
        summary="Hidden summary.",
        evidence=[
            Evidence(
                id="evi_hidden",
                description="SECRET EVALUATION TRACE",
                source_text="SECRET SOURCE QUOTE",
            )
        ],
    )
    response = HypothesisSpace(
        research_question="Why did X happen?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="Theory rival.",
                source="text",
                generation_evidence_ids=["evi_hidden"],
                generation_rationale="Derived from theory.",
                theoretical_basis="Theory.",
                causal_mechanism="A process.",
                observable_predictions=[],
            )
        ],
    )

    def fake_call(prompt: str, *_args, **_kwargs) -> HypothesisSpace:
        captured["prompt"] = prompt
        return response

    view = build_hypothesis_generation_view(
        extraction,
        InferenceDesign(mode="theory_first", rationale="Pre-specified theory."),
    )
    with patch("pt.pass_hypothesize.call_llm", side_effect=fake_call):
        result = run_hypothesize(
            extraction,
            theories="A pre-specified causal theory.",
            generation_view=view,
            trace_id="theory-first-exposure",
        )

    assert "SECRET EVALUATION TRACE" not in captured["prompt"]
    assert "SECRET SOURCE QUOTE" not in captured["prompt"]
    assert result.hypotheses[0].generation_evidence_ids == []
    assert result.hypotheses[0].source == "generated"


def test_full_corpus_exposure_is_system_recorded_for_every_hypothesis() -> None:
    extraction = ExtractionResult(
        summary="Fixture.",
        evidence=[
            Evidence(id="evi_1", description="One", source_text="Quote one"),
            Evidence(id="evi_2", description="Two", source_text="Quote two"),
        ],
    )
    response = HypothesisSpace(
        research_question="Why did X happen?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="Corpus rival.",
                source="generated",
                generation_evidence_ids=[],
                generation_rationale="A contrast.",
                theoretical_basis="Theory.",
                causal_mechanism="A process.",
                observable_predictions=[],
            )
        ],
    )
    view = build_hypothesis_generation_view(
        extraction,
        InferenceDesign(mode="exploratory_full_corpus"),
    )
    with patch("pt.pass_hypothesize.call_llm", return_value=response):
        result = run_hypothesize(
            extraction,
            generation_view=view,
            trace_id="full-exposure",
        )

    assert result.hypotheses[0].generation_evidence_ids == ["evi_1", "evi_2"]


def test_hypothesis_prompt_uses_quote_not_repeated_source_body() -> None:
    captured: dict[str, str] = {}
    extraction = ExtractionResult(
        summary="Fixture.",
        evidence=[
            Evidence(
                id="evi_1",
                description="A diagnostic statement.",
                source_text="REPEATED_FULL_BODY " * 2_000,
                source_quote="Exact diagnostic quote.",
            )
        ],
    )
    response = HypothesisSpace(
        research_question="Why did X happen?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="A corpus rival.",
                source="generated",
                generation_rationale="A contrast.",
                theoretical_basis="Theory.",
                causal_mechanism="A process.",
                observable_predictions=[],
            )
        ],
    )

    def fake_call(prompt: str, *_args, **_kwargs) -> HypothesisSpace:
        captured["prompt"] = prompt
        return response

    with patch("pt.pass_hypothesize.call_llm", side_effect=fake_call):
        run_hypothesize(extraction, trace_id="compact-hypothesis-input")

    assert "Exact diagnostic quote." in captured["prompt"]
    assert "REPEATED_FULL_BODY" not in captured["prompt"]


def test_pipeline_rejects_invalid_critic_model_before_extraction() -> None:
    with (
        patch("pt.pipeline.run_extract") as extraction,
        pytest.raises(ValueError, match="not approved for process tracing"),
    ):
        run_pipeline(
            "A source body.",
            critic=True,
            critic_model="claude-haiku-4-5",
        )
    extraction.assert_not_called()


def test_matrix_batch_context_omits_other_rows_prose_and_exclusions() -> None:
    evidence = [
        {
            "id": "e1",
            "description": "FIRST ROW PROSE",
            "source_id": "source",
            "source_group": "group",
            "source_genre": "transcript",
            "evidence_type": "account",
            "approximate_date": None,
        },
        {
            "id": "e2",
            "description": "SECOND ROW PROSE",
            "source_id": "source",
            "source_group": "group",
            "source_genre": "transcript",
            "evidence_type": "account",
            "approximate_date": None,
        },
    ]
    corpus_index = _matrix_corpus_index(evidence)
    exclusion = {
        "reasons": ["hypothesis_generation"],
        "related_hypothesis_ids": ["h1"],
    }
    batch_exclusions = _matrix_batch_exclusions(
        {"e1": exclusion, "e2": exclusion},  # type: ignore[dict-item]
        ["e1"],
    )

    assert [item["id"] for item in corpus_index] == ["e1", "e2"]
    assert all("description" not in item for item in corpus_index)
    assert batch_exclusions == {"e1": exclusion}


def test_generation_view_reconciles_material_refinement_without_rewriting_history() -> None:
    design = InferenceDesign(mode="exploratory_full_corpus")
    initial = ExtractionResult(
        summary="Fixture.",
        evidence=[
            Evidence(
                id="evi_removed",
                description="Later rejected.",
                source_text="Original quote",
                source_id="source_a",
            ),
            Evidence(
                id="evi_retained",
                description="Retained.",
                source_text="Retained quote",
                source_id="source_b",
            ),
        ],
    )
    view = build_hypothesis_generation_view(initial, design)
    refined = ExtractionResult(
        summary="Fixture.",
        evidence=[
            initial.evidence[1].model_copy(deep=True),
            Evidence(
                id="evi_added",
                description="Found during refinement.",
                source_text="New quote",
                source_id="source_b",
            ),
        ],
    )

    assert require_generation_view_integrity(
        refined,
        design,
        view,
        added_evidence_ids={"evi_added"},
        removed_evidence_ids={"evi_removed"},
    ) is view


def test_generation_view_rejects_unrecorded_source_lineage_rewrite() -> None:
    design = InferenceDesign(mode="exploratory_full_corpus")
    initial = ExtractionResult(
        summary="Fixture.",
        evidence=[
            Evidence(
                id="evi_1",
                description="Trace.",
                source_text="Quote",
                source_id="source_a",
            )
        ],
    )
    view = build_hypothesis_generation_view(initial, design)
    rewritten = initial.model_copy(deep=True)
    rewritten.evidence[0].source_id = "source_b"

    with pytest.raises(ValueError, match="source assignments changed"):
        require_generation_view_integrity(rewritten, design, view)
