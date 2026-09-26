"""Tests for Pass 5 refinement prompt contracts.

mock-ok: These tests replace the provider call to inspect the prompt contract
that guards live refinement behavior.
"""

from __future__ import annotations

import hashlib

import pytest

from pt.pass_refine import (
    _materialize_refinement,
    _refinement_response_model,
    run_refine,
)
from pt.schemas import (
    AbsenceResult,
    Actor,
    BayesianResult,
    Evidence,
    Event,
    EvidenceUpdate,
    ExtractionResult,
    Hypothesis,
    HypothesisPosterior,
    HypothesisSpace,
    HypothesisVerdict,
    Mechanism,
    Prediction,
    RefinementResult,
    SourceSpan,
    SynthesisResult,
)


def _extraction() -> ExtractionResult:
    return ExtractionResult(
        summary="A coup unfolds through planning and coercion.",
        actors=[Actor(id="actor_bonaparte", name="Bonaparte", description="general")],
        events=[Event(id="evt_coup", description="Coup occurs", date="1799")],
        mechanisms=[Mechanism(id="mech_coercion", description="Military coercion")],
        evidence=[
            Evidence(
                id="evi_resistance",
                description="Deputies resisted before troops intervened",
                source_text="Deputies resisted before troops intervened.",
                evidence_type="empirical",
                approximate_date="1799",
            )
        ],
    )


def _packet_extraction() -> ExtractionResult:
    extraction = _extraction().model_copy(deep=True)
    source_text = extraction.evidence[0].source_text
    extraction.evidence[0].source_id = "source_a"
    extraction.evidence[0].source_span_id = "span_c01_001"
    extraction.evidence[0].source_quote = source_text
    extraction.source_spans = [
        SourceSpan(
            id="span_c01_001",
            source_text=source_text,
            source_text_sha256=hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
            allowed_source_ids=["source_a"],
            attribution="explicit_marker",
        )
    ]
    return ExtractionResult.model_validate(extraction.model_dump())


def _space() -> HypothesisSpace:
    return HypothesisSpace(
        research_question="Why did the coup produce the Consulate?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="Military coercion was decisive",
                source="generated",
                generation_rationale="A generated agency rival.",
                theoretical_basis="Agency account",
                causal_mechanism="Troops coerced deputies",
                observable_predictions=[
                    Prediction(id="pred_h1_01", description="Deputies resist before coercion")
                ],
            )
        ],
    )


def _bayesian() -> BayesianResult:
    return BayesianResult(
        posteriors=[
            HypothesisPosterior(
                hypothesis_id="h1",
                prior=1.0,
                updates=[
                    EvidenceUpdate(
                        evidence_id="evi_resistance",
                        likelihood_ratio=4.0,
                        prior=1.0,
                        posterior=1.0,
                    )
                ],
                final_posterior=1.0,
                robustness="robust",
                top_drivers=["evi_resistance"],
            )
        ],
        ranking=["h1"],
    )


def _synthesis() -> SynthesisResult:
    return SynthesisResult(
        verdicts=[
            HypothesisVerdict(
                hypothesis_id="h1",
                status="supported",
                key_evidence_for=["evi_resistance"],
                key_evidence_against=[],
                reasoning="Evidence favors coercion.",
                steelman="Coercion explains the endpoint.",
            )
        ],
        comparative_analysis="H1 dominates.",
        analytical_narrative="The sequence favors coercion.",
        limitations=[],
        suggested_further_tests=[],
    )


@pytest.mark.plans(3)
def test_refine_prompt_forbids_hypothesis_ids_as_causal_edge_endpoints(monkeypatch):
    captured: dict[str, str] = {}

    def fake_call_llm(prompt: str, response_model: type, **kwargs):
        captured["prompt"] = prompt
        return RefinementResult(analyst_notes="No changes.")

    monkeypatch.setattr("pt.pass_refine.call_llm", fake_call_llm)

    run_refine(
        "Deputies resisted before troops intervened.",
        _extraction(),
        _space(),
        _bayesian(),
        AbsenceResult(evaluations=[]),
        _synthesis(),
        trace_id="trace-refine-test",
    )

    prompt = captured["prompt"]
    assert "Valid Existing Causal-Edge Endpoints" in prompt
    assert "actor_bonaparte (actor)" in prompt
    assert "evt_coup (event, date=1799)" in prompt
    assert "mech_coercion (mechanism)" in prompt
    assert "evi_resistance (evidence)" in prompt
    assert "Do NOT use hypothesis IDs" in prompt
    assert "evi_ref_01 -> h3" in prompt
    assert "diagnostic evidence-hypothesis relationships" in prompt
    assert "None; set source provenance fields to null." in prompt
    assert "[span_c00_001]" in prompt
    assert "Do NOT return `source_text`, `source_text_support`" in prompt
    assert "`source_id`, `support_source_id`" in prompt
    assert "distinctive exact `source_quote`" in prompt
    assert "distinctive exact `support_quote`" in prompt
    assert "or `support_source_span_id`" in prompt


def test_refine_prompt_lists_allowed_packet_source_ids(monkeypatch):
    captured: dict[str, str] = {}

    def fake_call_llm(prompt: str, response_model: type, **kwargs):
        captured["prompt"] = prompt
        return RefinementResult(analyst_notes="No changes.")

    monkeypatch.setattr("pt.pass_refine.call_llm", fake_call_llm)
    run_refine(
        "Deputies resisted before troops intervened.",
        _packet_extraction(),
        _space(),
        _bayesian(),
        AbsenceResult(evaluations=[]),
        _synthesis(),
        source_packet_ids=["source_a", "Source-B.1"],
        trace_id="trace-refine-source-ids",
    )

    assert "source_a, Source-B.1" in captured["prompt"]


def _packet_refinement_response_model():
    response_model = _refinement_response_model(
        {"span_c01_001": "Deputies resisted before troops intervened."},
        ["source_a"],
        {"evt_coup", "evi_resistance"},
        {"span_c01_001": {"source_a"}},
    )
    return response_model


def _new_evidence_payload(**overrides):
    payload = {
        "id": "evi_ref_01",
        "description": "Deputies resisted before military intervention.",
        "source_quote": "Deputies resisted before troops intervened",
        "rationale": "The first extraction omitted the sequence.",
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize(
    "overrides",
    [
        {"source_span_id": "span_unknown"},
        {"source_id": "source_a"},
        {"source_id": "source_unknown"},
        {"source_text": "Deputies resisted before troops intervened."},
    ],
)
def test_fresh_packet_refinement_rejects_unknown_or_freeform_source_fields(overrides):
    response_model = _packet_refinement_response_model()

    with pytest.raises(ValueError):
        response_model.model_validate(
            {
                "new_evidence": [_new_evidence_payload(**overrides)],
                "analyst_notes": "One omitted trace was recovered.",
            }
        )


def test_refinement_response_rejects_hypothesis_edge_endpoint():
    response_model = _packet_refinement_response_model()

    with pytest.raises(ValueError, match="unknown endpoints.*h1"):
        response_model.model_validate(
            {
                "new_causal_edges": [
                    {
                        "source_id": "evi_resistance",
                        "target_id": "h1",
                        "relationship": "supports",
                        "support_quote": "Deputies resisted before troops intervened",
                    }
                ],
                "analyst_notes": "Invalid evidence-to-hypothesis edge.",
            }
        )


def test_refinement_forbids_model_supplied_packet_source_id():
    response_model = _refinement_response_model(
        {"span_c01_001": "Source A records the intervention."},
        ["source_a", "source_b"],
        {"evi_resistance"},
        {"span_c01_001": {"source_a"}},
    )

    with pytest.raises(ValueError):
        response_model.model_validate(
            {
                "new_evidence": [
                    {
                        **_new_evidence_payload(),
                        "source_id": "source_b",
                    }
                ],
                "analyst_notes": "Wrong packet source.",
            }
        )


def test_refinement_materializes_selected_source_spans(monkeypatch):
    def fake_call_llm(prompt: str, response_model: type, **kwargs):
        return response_model.model_validate(
            {
                "new_evidence": [_new_evidence_payload()],
                "new_causal_edges": [
                    {
                        "source_id": "evi_resistance",
                        "target_id": "evi_ref_01",
                        "relationship": "precedes",
                        "support_quote": "Deputies resisted before troops intervened",
                    }
                ],
                "missing_mechanisms": [
                    {
                        "description": "Resistance prompted coercive intervention.",
                        "source_quote": "Deputies resisted before troops intervened",
                        "relevant_hypotheses": ["h1"],
                    }
                ],
                "analyst_notes": "One omitted trace was recovered.",
            }
        )

    monkeypatch.setattr("pt.pass_refine.call_llm", fake_call_llm)
    result = run_refine(
        "Deputies resisted before troops intervened.",
        _packet_extraction(),
        _space(),
        _bayesian(),
        AbsenceResult(evaluations=[]),
        _synthesis(),
        source_packet_ids=["source_a"],
        trace_id="trace-refine-materialize",
    )

    assert result.new_evidence[0].source_span_id == "span_c01_001"
    assert result.new_evidence[0].source_id == "source_a"
    assert result.new_evidence[0].source_text == (
        "Deputies resisted before troops intervened."
    )
    assert result.new_causal_edges[0].support_source_span_id == "span_c01_001"
    assert result.new_causal_edges[0].support_source_id == "source_a"
    assert result.new_causal_edges[0].source_text_support == (
        "Deputies resisted before troops intervened."
    )
    assert result.missing_mechanisms[0].source_span_id == "span_c01_001"
    assert result.missing_mechanisms[0].source_id == "source_a"
    assert result.missing_mechanisms[0].source_text_support == (
        "Deputies resisted before troops intervened."
    )


def test_refinement_resolves_quote_to_its_unique_span():
    source_spans = {
        "span_c01_001": "Deputies resisted before troops intervened.",
        "span_c01_002": "The constitution omitted a declaration of rights.",
    }
    span_source_ids = {
        "span_c01_001": {"source_a"},
        "span_c01_002": {"source_a"},
    }
    response_model = _refinement_response_model(
        source_spans,
        ["source_a"],
        {"evt_coup", "evi_resistance"},
        span_source_ids,
    )

    response = response_model.model_validate(
        {
            "new_evidence": [
                _new_evidence_payload(
                    description="The constitution omitted a declaration of rights.",
                    source_quote="omitted a declaration of rights",
                )
            ],
            "analyst_notes": "The quote is authoritative; code assigns its span.",
        }
    )
    result = _materialize_refinement(response, source_spans, span_source_ids)

    assert result.new_evidence[0].source_span_id == "span_c01_002"
    assert result.new_evidence[0].source_quote == "omitted a declaration of rights"


def test_refinement_rejects_unmatched_quote():
    response_model = _packet_refinement_response_model()

    response = response_model.model_validate(
        {
            "new_evidence": [
                _new_evidence_payload(source_quote="No such passage exists here")
            ],
            "analyst_notes": "The quote is not in the corpus.",
        }
    )
    with pytest.raises(ValueError, match="exactly one admissible source span"):
        _materialize_refinement(
            response,
            {"span_c01_001": "Deputies resisted before troops intervened."},
            {"span_c01_001": {"source_a"}},
        )


def test_refinement_reelicits_once_after_quote_anchor_failure(monkeypatch):
    calls: list[tuple[str, str, str]] = []

    def fake_call(
        prompt: str,
        response_model: type,
        *,
        task: str,
        trace_id: str,
        **kwargs,
    ):
        calls.append((task, trace_id, prompt))
        if task == "process_tracing.refine":
            return response_model.model_validate(
                {
                    "new_evidence": [
                        _new_evidence_payload(source_quote="a nonliteral paraphrase")
                    ],
                    "analyst_notes": "One claim needs anchor repair.",
                }
            )
        return response_model.model_validate(
            {
                "anchors": [
                    {
                        "item_key": "new_evidence:evi_ref_01",
                        "source_span_id": "span_c01_001",
                        "source_quote": "Deputies resisted before troops intervened",
                    }
                ]
            }
        )

    monkeypatch.setattr("pt.pass_refine.call_llm", fake_call)
    monkeypatch.setattr("pt.pass_extract.call_llm", fake_call)
    result = run_refine(
        "Deputies resisted before troops intervened.",
        _packet_extraction(),
        _space(),
        _bayesian(),
        AbsenceResult(evaluations=[]),
        _synthesis(),
        source_packet_ids=["source_a"],
        trace_id="trace-refine-grounding-repair",
    )

    assert result.new_evidence[0].source_span_id == "span_c01_001"
    assert [trace_id for _, trace_id, _ in calls] == [
        "trace-refine-grounding-repair",
        "trace-refine-grounding-repair-grounding-repair-1",
    ]
    assert [task for task, _, _ in calls] == [
        "process_tracing.refine",
        "process_tracing.source_anchor_repair",
    ]
    assert "Repair ONLY the exact source-quote anchors" in calls[1][2]
