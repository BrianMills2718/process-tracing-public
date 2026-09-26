"""Extraction quality tests for the active `pt` pipeline.

mock-ok: These tests validate extraction contract expectations with a
deterministic LLM boundary. Real extraction quality belongs in gated live-LLM
golden tests, not default unit tests.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from pt.llm import LLMError
from pt.pass_extract import (
    _compact_causal_edge_inventory_json,
    _bounded_structure_consolidation_json,
    _causal_edge_response_model,
    _extraction_response_model,
    _materialize_inventory,
    _source_span_records,
    normalize_source_anchor,
    _split_extraction_chunks,
    _structure_response_model,
    _validate_structure_response,
    run_extract,
)
from pt.schemas import (
    AbsenceEvaluation,
    CausalEdge,
    Event,
    Evidence,
    ExtractionResult,
    SourceGenre,
    TextHypothesis,
)
from pt.segmented_source import load_segmented_source_bundle


def _source_text() -> str:
    return (
        "The Stamp Act of 1765 required colonists to pay taxes on printed materials. "
        "The Boston Massacre occurred in 1770 when British soldiers fired on colonial protesters. "
        "The Boston Tea Party in 1773 was a protest against British tea taxes."
    )


def _quality_extraction() -> ExtractionResult:
    return ExtractionResult(
        summary="British taxation and violence escalated colonial resistance before the Boston Tea Party.",
        events=[
            Event(
                id="evt_stamp_act",
                description="The Stamp Act of 1765 required colonists to pay taxes on printed materials.",
                date="1765",
            ),
            Event(
                id="evt_boston_massacre",
                description="British soldiers fired on colonial protesters during the Boston Massacre.",
                date="1770",
            ),
            Event(
                id="evt_boston_tea_party",
                description="Colonists protested British tea taxes through the Boston Tea Party.",
                date="1773",
            ),
        ],
        evidence=[
            Evidence(
                id="evi_stamp_act",
                description="Stamp Act taxes applied to printed materials.",
                source_text="The Stamp Act of 1765 required colonists to pay taxes on printed materials.",
                evidence_type="empirical",
                approximate_date="1765",
            ),
            Evidence(
                id="evi_boston_massacre",
                description="British soldiers fired on colonial protesters in 1770.",
                source_text="The Boston Massacre occurred in 1770 when British soldiers fired on colonial protesters.",
                evidence_type="empirical",
                approximate_date="1770",
            ),
        ],
    )


def _selected_span_for(response_model, quote: str) -> str:
    """Select the first admissible span containing the quote, as a producer would."""

    normalized = normalize_source_anchor(quote)
    for span_id in sorted(response_model.admissible_source_span_ids):
        if normalized in normalize_source_anchor(
            response_model.source_span_texts[span_id]
        ):
            return span_id
    return sorted(response_model.admissible_source_span_ids)[0]


def _inventory_candidate_response(response_model, extraction: ExtractionResult):
    payload = extraction.model_dump(
        exclude={"source_spans", "source_anchor_exclusions"}
    )
    payload["causal_edges"] = []
    payload["evidence"] = []
    for evidence in extraction.evidence:
        values = evidence.model_dump(
            exclude={"source_text", "source_span_id", "source_quote"}
        )
        values["source_quote"] = evidence.source_text
        values["source_span_id"] = _selected_span_for(
            response_model, evidence.source_text
        )
        values.pop("source_id", None)
        payload["evidence"].append(values)
    payload["hypotheses_in_text"] = []
    for hypothesis in extraction.hypotheses_in_text:
        values = hypothesis.model_dump(
            exclude={"source_text", "source_span_id", "source_quote"}
        )
        values["source_quote"] = hypothesis.source_text
        values["source_span_id"] = _selected_span_for(
            response_model, hypothesis.source_text
        )
        values.pop("source_id", None)
        payload["hypotheses_in_text"].append(values)
    return response_model.model_validate(payload)


def _mock_extraction_call(prompt, response_model, **kwargs):
    if response_model.__name__ == "CausalEdgesResponse":
        return response_model.model_validate({"causal_edges": []})
    return _inventory_candidate_response(response_model, _quality_extraction())


def test_extraction_preserves_source_quotes_and_meaningful_descriptions():
    with patch("pt.pass_extract.call_llm", side_effect=_mock_extraction_call):
        extraction = run_extract(_source_text(), trace_id="test-extraction")

    assert len(extraction.events) >= 3
    for event in extraction.events:
        assert event.description != "N/A"
        assert "Description_Not_Found" not in event.description
        assert len(event.description) >= 20

    for evidence in extraction.evidence:
        assert evidence.source_text
        assert evidence.source_text in _source_text()
        assert len(evidence.description) >= 20


def test_targeted_extraction_focus_is_explicit_without_replacing_source_text(
    monkeypatch,
):
    prompts: list[str] = []

    def capture_call(prompt, response_model, **kwargs):
        prompts.append(prompt)
        return _mock_extraction_call(prompt, response_model, **kwargs)

    monkeypatch.setattr("pt.pass_extract.call_llm", capture_call)
    extraction = run_extract(
        _source_text(),
        analysis_focus_context=(
            '{"frozen_hypotheses":[{"id":"h1","observable_predictions":'
            '[{"id":"pred_h1_01","description":"Tax timing matters."}]}]}'
        ),
        trace_id="test-focused-extraction",
    )

    assert extraction.evidence
    assert "## Accepted analytical focus" in prompts[0]
    assert "pred_h1_01" in prompts[0]
    assert "Scan every corpus chunk" in prompts[0]
    assert _source_text() in prompts[0]


def test_targeted_extraction_schema_bounds_per_chunk_inventory():
    response_model = _extraction_response_model(
        {"span_c01_001": "A sufficiently long exact source span."},
        None,
        focused=True,
    )
    schema = response_model.model_json_schema()["properties"]

    assert schema["actors"]["maxItems"] == 6
    assert schema["events"]["maxItems"] == 6
    assert schema["mechanisms"]["maxItems"] == 4
    assert schema["evidence"]["maxItems"] == 6
    assert schema["hypotheses_in_text"]["maxItems"] == 3


def test_extraction_contract_preserves_source_markers_in_prompt_and_schema():
    captured_prompts: list[str] = []

    def _capture_call(prompt, schema, **kwargs):
        captured_prompts.append(prompt)
        return schema.model_validate({"summary": "No retained causal trace."})

    with patch("pt.pass_extract.call_llm", side_effect=_capture_call):
        run_extract("Source A says the committee accepted the decree.", trace_id="source-marker-contract")

    prompt = captured_prompts[0].lower()
    source_text_schema = Evidence.model_json_schema()["properties"]["source_text"]["description"].lower()

    assert "source provenance is part of the evidence" in prompt
    assert "must return `source_span_id`" in prompt
    assert "occurs inside the span you selected" in prompt
    assert "there is no repair step" in prompt
    assert "persists both the quote and full span" in prompt
    assert "short `source_quote` copied verbatim" in prompt
    assert "executable anchor" in prompt
    assert "do not return `source_id`" in prompt
    assert "code assigns that source id after validation" in prompt
    assert "preserve source markers" in source_text_schema
    assert "citation labels" in source_text_schema


def test_extraction_contract_uses_source_packet_for_marker_coverage():
    captured_prompts: list[str] = []

    def _capture_call(prompt, schema, **kwargs):
        captured_prompts.append(prompt)
        return schema.model_validate({"summary": "No retained causal trace."})

    source_packet_context = (
        "Case: test\n"
        "Sources:\n"
        "- Constitution of the Year VIII; id=source_c; kind=primary legal text; "
        "text_markers=Source C; observability=formal powers and institutional constraints"
    )

    with patch("pt.pass_extract.call_llm", side_effect=_capture_call):
        run_extract(
            "Source C says the First Consul promulgates laws and appoints officials.",
            source_packet_context=source_packet_context,
            trace_id="source-packet-extract-contract",
        )

    prompt = captured_prompts[0].lower()

    assert "accepted source-packet contract" in prompt
    assert "packet metadata is not itself evidence" in prompt
    assert "for every accepted source whose configured marker appears" in prompt
    assert "legal, constitutional, procedural" in prompt
    assert "source c" in prompt
    assert "constitution of the year viii" in prompt


@pytest.mark.plans(49)
def test_extraction_requires_an_admissible_typed_span_id():
    response_model = _extraction_response_model(
        {"span_c01_001": "Source A says the committee rejected the decree."},
        ["source_a"],
        {"span_c01_001": {"source_a"}},
    )
    evidence = {
        "id": "evi_rejection",
        "description": "The committee rejected the decree.",
        "source_quote": "committee rejected the decree",
    }

    with pytest.raises(ValueError, match="source_span_id"):
        response_model.model_validate(
            {"summary": "The committee rejected the decree.", "evidence": [evidence]}
        )
    with pytest.raises(ValueError, match="source_span_id"):
        response_model.model_validate(
            {
                "summary": "The committee rejected the decree.",
                "evidence": [{**evidence, "source_span_id": "span_c01_999"}],
            }
        )
    accepted = response_model.model_validate(
        {
            "summary": "The committee rejected the decree.",
            "evidence": [{**evidence, "source_span_id": "span_c01_001"}],
        }
    )
    assert accepted.evidence[0].source_span_id == "span_c01_001"
    schema = response_model.model_json_schema()
    evidence_schema = schema["$defs"]["EvidenceSpanCandidate"]
    assert "source_span_id" in evidence_schema["required"]
    span_schema = evidence_schema["properties"]["source_span_id"]
    assert span_schema.get("enum", [span_schema.get("const")]) == ["span_c01_001"]


@pytest.mark.parametrize("source_id", ["source_a", "source_unknown"])
def test_fresh_packet_extraction_forbids_model_supplied_source_id(source_id):
    response_model = _extraction_response_model(
        {"span_c01_001": "Source A says the committee rejected the decree."},
        ["source_a"],
        {"span_c01_001": {"source_a"}},
    )
    evidence = {
        "id": "evi_rejection",
        "description": "The committee rejected the decree.",
        "source_span_id": "span_c01_001",
        "source_quote": "committee rejected the decree",
    }
    evidence["source_id"] = source_id

    with pytest.raises(ValueError):
        response_model.model_validate(
            {"summary": "The committee rejected the decree.", "evidence": [evidence]}
        )


def test_fresh_extraction_forbids_freeform_source_text():
    response_model = _extraction_response_model(
        {"span_c01_001": "Source A says the committee rejected the decree."},
        ["source_a"],
        {"span_c01_001": {"source_a"}},
    )

    with pytest.raises(ValueError, match="source_text"):
        response_model.model_validate(
            {
                "summary": "The committee rejected the decree.",
                "evidence": [
                    {
                        "id": "evi_rejection",
                        "description": "The committee rejected the decree.",
                        "source_span_id": "span_c01_001",
                        "source_quote": "committee rejected the decree",
                        "source_text": "A paraphrase cannot enter this contract.",
                    }
                ],
            }
        )


def test_fresh_packet_extraction_materializes_exact_span_and_known_source():
    source_spans = {
        "span_c01_001": "Source A records: \u201cThe committee rejected the decree.\u201d"
    }
    records = _source_span_records(source_spans, {"source_a": ["Source A"]})
    response_model = _extraction_response_model(
        source_spans,
        ["source_a"],
        {record.id: set(record.allowed_source_ids) for record in records},
    )

    response = response_model.model_validate(
        {
            "summary": "The committee rejected the decree.",
            "evidence": [
                {
                    "id": "evi_rejection",
                    "description": "The committee rejected the decree.",
                    "source_span_id": "span_c01_001",
                    "source_quote": "The committee rejected the decree",
                }
            ],
        }
    )
    result = _materialize_inventory(response, source_spans, records)

    assert result.evidence[0].source_id == "source_a"
    assert result.evidence[0].source_span_id == "span_c01_001"
    assert result.evidence[0].source_text == source_spans["span_c01_001"]
    assert result.source_spans[0].id == "span_c01_001"
    assert result.source_spans[0].source_text == source_spans["span_c01_001"]


def test_fresh_extraction_binds_the_selected_span():
    source_spans = {
        "span_c01_001": "Source A records that the committee rejected the decree.",
        "span_c01_002": "Source A later records that troops dispersed the deputies.",
    }
    response_model = _extraction_response_model(
        source_spans,
        ["source_a"],
        {span_id: {"source_a"} for span_id in source_spans},
    )

    response = response_model.model_validate(
        {
            "summary": "The committee process became coercive.",
            "evidence": [
                {
                    "id": "evi_dispersal",
                    "description": "Troops dispersed the deputies.",
                    "source_span_id": "span_c01_002",
                    "source_quote": "troops dispersed the deputies",
                }
            ],
        }
    )
    records = _source_span_records(source_spans, {"source_a": ["Source A"]})
    result = _materialize_inventory(response, source_spans, records)

    assert result.evidence[0].source_span_id == "span_c01_002"
    assert result.evidence[0].source_quote == "troops dispersed the deputies"
    assert result.source_anchor_exclusions == []


@pytest.mark.plans(49)
def test_duplicate_quote_in_two_spans_is_valid_when_one_span_is_selected():
    repeated = "SECRET -- NO FOREIGN DISSEM -- the ministers met at noon."
    source_spans = {
        "span_c01_001": repeated,
        "span_c01_002": repeated,
    }
    response_model = _extraction_response_model(source_spans, None)
    response = response_model.model_validate(
        {
            "summary": "A repeated meeting notice.",
            "evidence": [
                {
                    "id": "evi_meeting",
                    "description": "The ministers met at noon.",
                    "source_span_id": "span_c01_002",
                    "source_quote": "the ministers met at noon",
                }
            ],
        }
    )

    result = _materialize_inventory(response, source_spans)

    assert result.evidence[0].source_span_id == "span_c01_002"
    assert result.source_anchor_exclusions == []


@pytest.mark.plans(49)
def test_malformed_quote_is_excluded_with_zero_additional_llm_calls(monkeypatch):
    calls: list[str] = []

    def fake_call(prompt, response_model, *, task, trace_id, **kwargs):
        calls.append(task)
        if task == "process_tracing.extract_inventory":
            return response_model.model_validate(
                {
                    "summary": "One grounded and one malformed trace.",
                    "evidence": [
                        {
                            "id": "evi_valid",
                            "description": "Source A records a passage.",
                            "source_span_id": "span_c01_001",
                            "source_quote": "Source A records one adequately long",
                        },
                        {
                            "id": "evi_malformed",
                            "description": "A paraphrase that is not in the span.",
                            "source_span_id": "span_c01_001",
                            "source_quote": "a nonliteral paraphrase",
                        },
                    ],
                }
            )
        raise AssertionError(f"unexpected LLM call: {task}")

    monkeypatch.setattr("pt.pass_extract.call_llm", fake_call)
    result = run_extract(
        "Source A records one adequately long source passage.",
        trace_id="trace-no-repair",
    )

    assert calls == ["process_tracing.extract_inventory"]
    assert [item.id for item in result.evidence] == ["evi_valid"]
    assert result.evidence[0].source_span_id == "span_c01_001"
    exclusion = result.source_anchor_exclusions[0]
    assert exclusion.item_key == "evidence:evi_malformed"
    assert exclusion.reason == "quote_not_in_selected_span"
    assert exclusion.selected_source_span_id == "span_c01_001"
    assert exclusion.matching_source_span_ids == []


def test_extraction_does_not_relabel_unrelated_failure_as_grounding_repair(monkeypatch):
    calls = 0

    def fake_call(prompt, response_model, **kwargs):
        nonlocal calls
        calls += 1
        raise LLMError("provider unavailable")

    monkeypatch.setattr("pt.pass_extract.call_llm", fake_call)

    with pytest.raises(LLMError, match="provider unavailable"):
        run_extract(
            "Source A records one adequately long source passage.",
            trace_id="trace-provider-failure",
        )
    assert calls == 1


@pytest.mark.plans(49)
def test_exclusion_persists_and_withholds_ungrounded_structure(monkeypatch):
    calls: list[str] = []

    def fake_call(prompt, response_model, *, task, **kwargs):
        calls.append(task)
        if task == "process_tracing.extract_inventory":
            return response_model.model_validate(
                {
                    "summary": "One unresolved trace.",
                    "events": [
                        {
                            "id": "evt_unresolved",
                            "description": "An event inferred from the unresolved trace.",
                        }
                    ],
                    "evidence": [
                        {
                            "id": "evi_trace",
                            "description": "A trace requiring grounding.",
                            "source_span_id": "span_c01_003",
                            "source_quote": "one adequately long repeated passage",
                        },
                        {
                            "id": "evi_valid",
                            "description": "A distinct grounded trace.",
                            "source_span_id": "span_c01_003",
                            "source_quote": "one independently unique passage",
                        },
                    ],
                }
            )
        raise AssertionError(f"unexpected LLM call: {task}")

    monkeypatch.setattr("pt.pass_extract.call_llm", fake_call)

    result = run_extract(
        "Source A records one adequately long repeated passage.\n\n"
        "Source A records one adequately long repeated passage.\n\n"
        "Source A records one independently unique passage.",
        trace_id="trace-selected-span-exclusion",
    )

    assert calls == ["process_tracing.extract_inventory"]
    assert [item.id for item in result.evidence] == ["evi_valid"]
    assert result.evidence[0].source_span_id == "span_c01_003"
    assert result.events == []
    assert result.summary.startswith("System note:")
    assert len(result.source_anchor_exclusions) == 1
    exclusion = result.source_anchor_exclusions[0]
    assert exclusion.item_key == "evidence:evi_trace"
    assert exclusion.claim == "A trace requiring grounding."
    assert exclusion.reason == "quote_not_in_selected_span"
    assert exclusion.selected_source_span_id == "span_c01_003"
    assert exclusion.matching_source_span_ids == ["span_c01_001", "span_c01_002"]


def test_packet_schema_uses_leading_marker_and_excludes_unassigned_spans():
    source_spans = {
        "span_c01_001": "Packet introduction.",
        "span_c01_002": "Source A records the committee vote.",
        "span_c01_003": "The same account records later resistance.",
        "span_c01_004": "Source B disputes Source A's account.",
    }
    records = _source_span_records(
        source_spans,
        {"source_a": ["Source A"], "source_b": ["Source B"]},
    )
    allowed = {record.id: set(record.allowed_source_ids) for record in records}

    assert records[0].attribution == "unassigned"
    assert records[1].allowed_source_ids == ["source_a"]
    assert records[2].attribution == "carried_marker_context"
    assert records[2].allowed_source_ids == ["source_a"]
    assert records[3].allowed_source_ids == ["source_b"]

    response_model = _extraction_response_model(
        source_spans,
        ["source_a", "source_b"],
        allowed,
    )
    valid = response_model.model_validate(
        {
            "summary": "A contested committee process.",
            "evidence": [
                {
                    "id": "evi_resistance",
                    "description": "The account records later resistance.",
                    "source_span_id": "span_c01_003",
                    "source_quote": "records later resistance",
                }
            ],
        }
    )
    materialized = _materialize_inventory(valid, source_spans, records)
    assert materialized.evidence[0].source_id == "source_a"

    with pytest.raises(ValueError, match="source_span_id"):
        response_model.model_validate(
            {
                "summary": "A contested committee process.",
                "evidence": [
                    {
                        "id": "evi_unavailable",
                        "description": "An inadmissible source claim.",
                        "source_span_id": "span_c01_001",
                        "source_quote": "Packet introduction",
                    }
                ],
            }
        )

    cross_reference_response = response_model.model_validate(
        {
            "summary": "Source B disputes Source A.",
            "evidence": [
                {
                    "id": "evi_dispute",
                    "description": "Source B disputes Source A's account.",
                    "source_span_id": "span_c01_004",
                    "source_quote": "Source B disputes Source A's account",
                }
            ],
        }
    )
    cross_reference_result = _materialize_inventory(
        cross_reference_response,
        source_spans,
        records,
    )
    assert cross_reference_result.evidence[0].source_id == "source_b"


def test_packet_marker_tie_remains_ambiguous():
    source_spans = {
        "span_c01_001": "Joint Statement records that the committee voted."
    }
    records = _source_span_records(
        source_spans,
        {
            "source_a": ["Joint Statement"],
            "source_b": ["Joint Statement"],
        },
    )

    assert records[0].attribution == "explicit_marker"
    assert records[0].allowed_source_ids == ["source_a", "source_b"]
    with pytest.raises(ValueError, match="no unambiguously attributed"):
        _extraction_response_model(
            source_spans,
            ["source_a", "source_b"],
            {record.id: set(record.allowed_source_ids) for record in records},
        )


def test_section_heading_ends_carried_packet_source_context():
    records = _source_span_records(
        {
            "span_c01_001": "Source A records a vote.",
            "span_c01_002": "The same account records resistance.",
            "span_c01_003": "Cross-source synthesis",
            "span_c01_004": "The packet as a whole favors a mixed explanation.",
        },
        {"source_a": ["Source A"]},
    )

    assert records[1].attribution == "carried_marker_context"
    assert records[2].attribution == "unassigned"
    assert records[3].attribution == "unassigned"
    assert records[3].allowed_source_ids == []


def test_canonical_packet_boundary_survives_document_and_page_headings():
    markers = {
        "source_a": ["[SOURCE source_a]"],
        "source_b": ["[SOURCE source_b]"],
    }
    first_records = _source_span_records(
        {
            "span_c01_001": "[SOURCE source_a]\nLocator: https://example.test/a",
            "span_c01_002": "23. Memorandum for the File",
            "span_c01_003": "Source A records a committee vote.",
        },
        markers,
    )
    second_records = _source_span_records(
        {
            "span_c02_001": "[Page 96]",
            "span_c02_002": "The same record describes later resistance.",
            "span_c02_003": "[SOURCE source_b]\nLocator: https://example.test/b",
            "span_c02_004": "Document 31",
        },
        markers,
        list(first_records[-1].allowed_source_ids),
    )

    assert all(record.allowed_source_ids == ["source_a"] for record in first_records)
    assert second_records[0].attribution == "carried_marker_context"
    assert second_records[0].allowed_source_ids == ["source_a"]
    assert second_records[1].allowed_source_ids == ["source_a"]
    assert second_records[2].attribution == "explicit_marker"
    assert second_records[2].allowed_source_ids == ["source_b"]
    assert second_records[3].allowed_source_ids == ["source_b"]


def test_causal_edge_schema_rejects_unknown_and_text_hypothesis_endpoints():
    extraction = _quality_extraction()
    extraction.hypotheses_in_text = [
        TextHypothesis(
            id="hyp_claim",
            description="A claim about causation.",
            source_text="The Stamp Act caused resistance.",
        )
    ]
    response_model = _causal_edge_response_model(extraction)

    for invalid_id in ("evt_invented", "hyp_claim"):
        with pytest.raises(ValueError):
            response_model.model_validate(
                {
                    "causal_edges": [
                        {
                            "source_id": "evt_stamp_act",
                            "target_id": invalid_id,
                            "relationship": "led to",
                            "support_evidence_ids": ["evi_stamp_act"],
                        }
                    ]
                }
            )


def test_causal_edge_schema_requires_known_grounded_evidence():
    extraction = _quality_extraction()
    response_model = _causal_edge_response_model(extraction)
    edge = {
        "source_id": "evt_stamp_act",
        "target_id": "evt_boston_massacre",
        "relationship": "escalated resistance before",
    }

    with pytest.raises(ValueError, match="support_evidence_ids"):
        response_model.model_validate({"causal_edges": [edge]})
    with pytest.raises(ValueError, match="evi_stamp_act"):
        response_model.model_validate(
            {
                "causal_edges": [
                    {**edge, "support_evidence_ids": ["evi_unknown"]}
                ]
            }
        )


def test_extraction_builds_edges_in_separate_typed_call():
    calls: list[tuple[str, str]] = []

    def fake_call(prompt, response_model, *, task, **kwargs):
        calls.append((task, response_model.__name__))
        if response_model.__name__ == "CausalEdgesResponse":
            return response_model.model_validate(
                {
                    "causal_edges": [
                        {
                            "source_id": "evt_stamp_act",
                            "target_id": "evt_boston_massacre",
                            "relationship": "escalated resistance before",
                            "support_evidence_ids": ["evi_stamp_act"],
                        }
                    ]
                }
            )
        return _inventory_candidate_response(response_model, _quality_extraction())

    with patch("pt.pass_extract.call_llm", side_effect=fake_call):
        result = run_extract(_source_text(), trace_id="split-extraction")

    assert calls == [
        ("process_tracing.extract_inventory", "ExtractionInventoryResponse"),
        ("process_tracing.extract_edges", "CausalEdgesResponse"),
    ]
    assert result.causal_edges[0].source_id == "evt_stamp_act"
    assert result.causal_edges[0].target_id == "evt_boston_massacre"


def test_structure_context_compacts_repeated_source_bodies_only_when_oversized():
    inventory = ExtractionResult(
        summary="One grounded trace.",
        evidence=[
            Evidence(
                id="evi_trace",
                description="The source records a grounded trace.",
                source_text="long immutable source body " * 300,
                source_quote="distinctive grounded trace quote",
                source_span_id="span_c01_001",
            )
        ],
        hypotheses_in_text=[
            TextHypothesis(
                id="hyp_trace",
                description="The source advances a grounded causal claim.",
                source_text="long immutable hypothesis body " * 300,
                source_quote="distinctive causal claim quote",
                source_span_id="span_c01_002",
            )
        ],
    )

    full_json, full_compacted = _bounded_structure_consolidation_json(
        [inventory],
        max_chars=20_000,
    )
    compact_json, compacted = _bounded_structure_consolidation_json(
        [inventory],
        max_chars=2_000,
    )

    assert full_compacted is False
    assert "long immutable source body" in full_json
    assert compacted is True
    compact_payload = json.loads(compact_json)
    accepted = compact_payload["accepted_evidence"][0]
    assert "source_text" not in accepted
    assert "source_quote" not in accepted
    assert accepted["source_span_id"] == "span_c01_001"
    accepted_hypothesis = compact_payload["accepted_text_hypotheses"][0]
    assert "source_text" not in accepted_hypothesis
    assert "source_quote" not in accepted_hypothesis


def test_structure_context_fails_locally_when_compaction_is_still_oversized():
    inventory = ExtractionResult(
        summary="A" * 500,
        evidence=[
            Evidence(
                id="evi_trace",
                description="B" * 500,
                source_text="C" * 2_000,
                source_quote="distinctive grounded trace quote",
            )
        ],
    )

    with pytest.raises(ValueError, match="hierarchical structure batching"):
        _bounded_structure_consolidation_json([inventory], max_chars=200)


def _edge_extraction(evidence_count: int, body_repeats: int) -> ExtractionResult:
    return ExtractionResult(
        summary="Grounded traces.",
        events=[Event(id="evt_trace", description="A grounded event.")],
        evidence=[
            Evidence(
                id=f"evi_trace_{index:03d}",
                description=f"The source records grounded trace {index}.",
                source_text="long immutable source body " * body_repeats,
                source_quote="long immutable source body",
                source_span_id=f"span_c01_{index:03d}",
            )
            for index in range(evidence_count)
        ],
    )


@pytest.mark.plans(49)
def test_edge_inventory_never_carries_a_source_body():
    extraction = _edge_extraction(evidence_count=1, body_repeats=300)

    compact_json = _compact_causal_edge_inventory_json(extraction)

    assert "source_text" not in compact_json
    accepted = json.loads(compact_json)["evidence"][0]
    assert set(accepted) == {
        "id",
        "description",
        "source_quote",
        "source_span_id",
        "source_id",
        "approximate_date",
    }
    assert accepted["source_span_id"] == "span_c01_000"
    assert accepted["description"] == "The source records grounded trace 0."


@pytest.mark.plans(49)
def test_edge_inventory_grows_with_node_metadata_not_source_body_size():
    base = len(_compact_causal_edge_inventory_json(_edge_extraction(10, 10)))
    larger_bodies = len(
        _compact_causal_edge_inventory_json(_edge_extraction(10, 3_000))
    )
    doubled_nodes = len(_compact_causal_edge_inventory_json(_edge_extraction(20, 10)))

    assert larger_bodies == base
    per_item = (doubled_nodes - base) / 10
    assert 0.8 * per_item * 20 <= doubled_nodes <= 1.2 * per_item * 20 + 200


def test_edge_context_fails_locally_when_compact_inventory_is_oversized():
    extraction = ExtractionResult(
        summary="One trace.",
        events=[Event(id="evt_trace", description="A" * 500)],
        evidence=[
            Evidence(
                id="evi_trace",
                description="B" * 500,
                source_text="C" * 2_000,
            )
        ],
    )

    with pytest.raises(ValueError, match="hierarchical edge batching"):
        _compact_causal_edge_inventory_json(extraction, max_chars=200)


@pytest.mark.plans(49)
def test_oversized_edge_prompt_fails_before_the_edge_call(monkeypatch):
    tasks: list[str] = []

    def fake_call(prompt, response_model, *, task, **kwargs):
        tasks.append(task)
        if task == "process_tracing.extract_inventory":
            return _inventory_candidate_response(response_model, _quality_extraction())
        raise AssertionError(f"provider must not be called for {task}")

    monkeypatch.setattr("pt.pass_extract.call_llm", fake_call)
    monkeypatch.setattr(
        "pt.pass_extract.task_max_prompt_tokens",
        lambda task: 10 if task == "process_tracing.extract_edges" else 32_000,
    )

    with pytest.raises(ValueError, match="edge prompt ceiling before provider dispatch"):
        run_extract(_source_text(), trace_id="edge-ceiling")

    assert tasks == ["process_tracing.extract_inventory"]


@pytest.mark.plans(49)
def test_edge_call_rejection_preserves_completed_inventory_checkpoints(
    monkeypatch, tmp_path
):
    chunks = ["Chunk one exact trace.", "Chunk two exact trace."]
    monkeypatch.setattr("pt.pass_extract._split_extraction_chunks", lambda text: chunks)

    def rejected_at_edges(prompt, response_model, *, task, **kwargs):
        if task == "process_tracing.extract_inventory":
            quote = "exact trace"
            return _inventory_candidate_response(
                response_model,
                ExtractionResult(
                    summary="Chunk complete.",
                    events=[Event(id="evt_chunk", description="A chunk event")],
                    evidence=[
                        Evidence(
                            id="evi_chunk",
                            description="The chunk records an exact trace.",
                            source_text=quote,
                        )
                    ],
                ),
            )
        if task == "process_tracing.extract_structure":
            return response_model.model_validate(
                {
                    "summary": "Both chunks consolidated.",
                    "events": [{"id": "evt_joint", "description": "Joint event"}],
                }
            )
        raise LLMError("Budget reservation exceeds budget scope limit")

    with patch("pt.pass_extract.call_llm", side_effect=rejected_at_edges), pytest.raises(
        LLMError, match="Budget reservation exceeds"
    ):
        run_extract(
            "ignored",
            trace_id="edge-budget-rejection",
            checkpoint_dir=tmp_path,
            max_workers=1,
        )

    assert (tmp_path / "inventory-0001.json").is_file()
    assert (tmp_path / "inventory-0002.json").is_file()

    resumed: list[str] = []

    def resume_call(prompt, response_model, *, task, **kwargs):
        resumed.append(task)
        if task == "process_tracing.extract_structure":
            return response_model.model_validate(
                {
                    "summary": "Both chunks consolidated.",
                    "events": [{"id": "evt_joint", "description": "Joint event"}],
                }
            )
        if task == "process_tracing.extract_edges":
            return response_model.model_validate({"causal_edges": []})
        raise AssertionError(f"completed inventory must not be repaid: {task}")

    with patch("pt.pass_extract.call_llm", side_effect=resume_call):
        run_extract(
            "ignored",
            trace_id="edge-budget-resume",
            checkpoint_dir=tmp_path,
            max_workers=1,
        )

    assert resumed == [
        "process_tracing.extract_structure",
        "process_tracing.extract_edges",
    ]


def test_extraction_chunks_preserve_paragraphs_without_overlap():
    paragraphs = [
        "First exact paragraph " + "a" * 35,
        "Second exact paragraph " + "b" * 35,
        "Third exact paragraph " + "c" * 35,
    ]
    text = "\n\n".join(paragraphs)

    chunks = _split_extraction_chunks(text, max_chars=100)

    assert len(chunks) == 3
    assert all(sum(paragraph in chunk for chunk in chunks) == 1 for paragraph in paragraphs)


def test_extraction_chunks_bound_an_oversized_paragraph():
    chunks = _split_extraction_chunks("word " * 80, max_chars=75)

    assert len(chunks) > 1
    assert all(len(chunk) <= 75 for chunk in chunks)


def test_long_extraction_consolidates_grounded_chunks_before_edges():
    chunk_one = "Chunk one exact trace. " + "context " * 480
    chunk_two = "Chunk two exact trace. " + "context " * 480
    text = f"{chunk_one}\n\n{chunk_two}"
    inventory_call = 0
    tasks: list[str] = []

    def fake_call(prompt, response_model, *, task, **kwargs):
        nonlocal inventory_call
        tasks.append(task)
        if response_model.__name__ == "ExtractionInventoryResponse":
            inventory_call += 1
            quote = (
                "Chunk one exact trace."
                if inventory_call == 1
                else "Chunk two exact trace."
            )
            extraction = ExtractionResult(
                summary=f"Chunk {inventory_call} summary.",
                events=[
                    Event(
                        id=f"evt_chunk_{inventory_call}",
                        description=f"Chunk {inventory_call} event",
                    )
                ],
                evidence=[
                    Evidence(
                        id=f"evi_chunk_{inventory_call}",
                        description=f"Chunk {inventory_call} trace",
                        source_text=quote,
                    )
                ],
            )
            return _inventory_candidate_response(response_model, extraction)
        if response_model.__name__ == "ExtractionStructureResponse":
            return ExtractionResult.model_validate(
                {
                    "summary": "The two chunks describe one consolidated process.",
                    "events": [
                        {
                            "id": "evt_consolidated",
                            "description": "One consolidated event",
                        }
                    ],
                    "evidence": [],
                    "hypotheses_in_text": [],
                    "causal_edges": [],
                    "source_anchor_exclusions": [],
                }
            )
        if response_model.__name__ == "CausalEdgesResponse":
            return response_model.model_validate({"causal_edges": []})
        raise AssertionError(response_model.__name__)

    with patch("pt.pass_extract.call_llm", side_effect=fake_call):
        result = run_extract(text, trace_id="chunked-extraction", max_workers=1)

    assert tasks == [
        "process_tracing.extract_inventory",
        "process_tracing.extract_inventory",
        "process_tracing.extract_structure",
        "process_tracing.extract_edges",
    ]
    assert [item.id for item in result.evidence] == [
        "c01_evi_chunk_1",
        "c02_evi_chunk_2",
    ]
    assert [item.id for item in result.events] == ["evt_consolidated"]


def test_extraction_inventories_run_concurrently(monkeypatch):
    chunks = [
        "Chunk one exact trace.",
        "Chunk two exact trace.",
        "Chunk three exact trace.",
    ]
    monkeypatch.setattr("pt.pass_extract._split_extraction_chunks", lambda text: chunks)
    active = 0
    maximum_active = 0
    lock = threading.Lock()

    def fake_call(prompt, response_model, *, task, **kwargs):
        nonlocal active, maximum_active
        if task == "process_tracing.extract_inventory":
            with lock:
                active += 1
                maximum_active = max(maximum_active, active)
            time.sleep(0.05)
            with lock:
                active -= 1
            return _inventory_candidate_response(
                response_model,
                ExtractionResult(summary="No relevant process evidence."),
            )
        if task == "process_tracing.extract_structure":
            return response_model.model_validate(
                {"summary": "No relevant process evidence."}
            )
        if task == "process_tracing.extract_edges":
            return response_model.model_validate({"causal_edges": []})
        raise AssertionError(task)

    with patch("pt.pass_extract.call_llm", side_effect=fake_call):
        run_extract("ignored", trace_id="parallel-extraction", max_workers=3)

    assert maximum_active >= 2


def test_extraction_resumes_completed_chunk_checkpoints(monkeypatch, tmp_path):
    chunks = ["Chunk one exact trace.", "Chunk two exact trace."]
    monkeypatch.setattr("pt.pass_extract._split_extraction_chunks", lambda text: chunks)
    first_run_inventory_calls = 0

    def fail_second_inventory(prompt, response_model, *, task, **kwargs):
        nonlocal first_run_inventory_calls
        assert task == "process_tracing.extract_inventory"
        first_run_inventory_calls += 1
        if first_run_inventory_calls == 2:
            raise RuntimeError("terminal chunk failed")
        return _inventory_candidate_response(
            response_model,
            ExtractionResult(summary="First chunk complete."),
        )

    with patch(
        "pt.pass_extract.call_llm", side_effect=fail_second_inventory
    ), pytest.raises(RuntimeError, match="terminal chunk failed"):
        run_extract(
            "ignored",
            trace_id="checkpoint-first-run",
            checkpoint_dir=tmp_path,
            max_workers=1,
        )

    assert first_run_inventory_calls == 2
    assert (tmp_path / "inventory-0001.json").is_file()
    assert not (tmp_path / "inventory-0002.json").exists()

    resumed_tasks: list[str] = []

    def resume_call(prompt, response_model, *, task, **kwargs):
        resumed_tasks.append(task)
        if task == "process_tracing.extract_inventory":
            return _inventory_candidate_response(
                response_model,
                ExtractionResult(summary="Second chunk complete."),
            )
        if task == "process_tracing.extract_structure":
            return response_model.model_validate(
                {"summary": "Both chunks consolidated."}
            )
        if task == "process_tracing.extract_edges":
            return response_model.model_validate({"causal_edges": []})
        raise AssertionError(task)

    with patch("pt.pass_extract.call_llm", side_effect=resume_call):
        run_extract(
            "ignored",
            trace_id="checkpoint-resume",
            checkpoint_dir=tmp_path,
            max_workers=1,
        )

    assert resumed_tasks == [
        "process_tracing.extract_inventory",
        "process_tracing.extract_structure",
    ]
    assert (tmp_path / "inventory-0002.json").is_file()

    with pytest.raises(ValueError, match="stale extraction checkpoint"):
        run_extract(
            "ignored",
            analysis_focus_context="A changed analytical focus.",
            trace_id="checkpoint-contract-change",
            checkpoint_dir=tmp_path,
            max_workers=1,
        )


def test_structure_consolidation_rejects_model_authored_anchor_exclusion():
    response = ExtractionResult(
        summary="Consolidated structure.",
        source_anchor_exclusions=[
            {
                "item_key": "evidence:evi_model_exclusion",
                "item_label": "model exclusion",
                "claim": "The model tried to exclude an anchor.",
                "rejected_quote": "missing quote",
                "matching_source_span_ids": [],
            }
        ],
    )

    with pytest.raises(
        ValueError,
        match="structure consolidation cannot author source-anchor exclusions",
    ):
        _validate_structure_response(response, _structure_response_model(set()))


def test_segmented_extraction_uses_upstream_atom_ids_as_source_spans():
    root = Path(__file__).resolve().parents[1]
    fixture_dir = root / "tests" / "fixtures" / "segmented_source_v1"
    bundle = load_segmented_source_bundle(
        fixture_dir / "source_document.json",
        fixture_dir / "segmentation_plan.json",
        producer_revision="75963cc4fdb0208e0108947e6b156a8d9895b648",
    )
    source_text = "".join(atom.exact_text for atom in bundle.source_document.atoms)
    first_atom = bundle.source_document.atoms[0]
    quote = first_atom.exact_text.splitlines()[0]
    captured_prompt = ""

    def fake_call(prompt, response_model, *, task, **kwargs):
        nonlocal captured_prompt
        captured_prompt = prompt
        assert task == "process_tracing.extract_inventory"
        return response_model.model_validate(
            {
                "summary": "One source-grounded planted trace.",
                "evidence": [
                    {
                        "id": "evi_segmented_trace",
                        "description": "The fixture states its research focus.",
                        "source_span_id": first_atom.atom_id,
                        "source_quote": quote,
                    }
                ],
            }
        )

    with patch("pt.pass_extract.call_llm", side_effect=fake_call):
        result = run_extract(
            source_text,
            segmented_source=bundle,
            trace_id="segmented-extraction",
        )

    assert [span.id for span in result.source_spans] == [
        atom.atom_id for atom in bundle.source_document.atoms
    ]
    assert result.evidence[0].source_span_id == first_atom.atom_id
    assert result.evidence[0].source_id == bundle.source_document.source_document_id
    assert first_atom.atom_id in captured_prompt
    assert "metadata, not observations or causal evidence" in captured_prompt
    assert "metadata, not observations or causal evidence" not in result.evidence[0].source_text


def test_extraction_sanitizes_non_ascii_evidence_ids():
    """LLM-assigned ids with accents/whitespace are normalized to ASCII so they
    survive later LLM round-trips (the fail-loud id match in pass_test)."""
    messy = ExtractionResult(
        summary="x",
        evidence=[
            Evidence(
                id="evi_levée_en_masse",
                description="a" * 25,
                source_text="text text",
            ),
            Evidence(
                id="evi_côté",
                description="b" * 25,
                source_text="text text",
            ),
            Evidence(
                id="evi_cote",
                description="c" * 25,
                source_text="text text",
            ),  # distinct raw; collides after strip
        ],
        causal_edges=[
            CausalEdge(
                source_id="evi_levée_en_masse",
                target_id="evi_cote",
                relationship="precedes",
            )
        ],
    )
    def _messy_call(prompt, response_model, **kwargs):
        if response_model.__name__ == "CausalEdgesResponse":
            return response_model.model_validate(
                {
                    "causal_edges": [
                        {
                            "source_id": "evi_levee_en_masse",
                            "target_id": "evi_cote_2",
                            "relationship": "precedes",
                            "support_evidence_ids": ["evi_levee_en_masse"],
                        }
                    ]
                }
            )
        inventory = messy.model_copy(update={"causal_edges": []}, deep=True)
        return _inventory_candidate_response(response_model, inventory)

    with patch("pt.pass_extract.call_llm", side_effect=_messy_call):
        extraction = run_extract("text " * 50, trace_id="t")
    ids = [e.id for e in extraction.evidence]
    assert ids == ["evi_levee_en_masse", "evi_cote", "evi_cote_2"]
    for i in ids:
        assert i.isascii()
    assert extraction.causal_edges[0].source_id == "evi_levee_en_masse"
    assert extraction.causal_edges[0].target_id == "evi_cote_2"


# ===== Slice 3: Source provenance metadata fields =====


class TestEvidenceProvenanceFields:
    """Evidence schema now carries source_group, source_genre, date_confidence,
    trace_production_relevance — all Optional, all None by default for backward compat."""

    def test_new_fields_default_to_none(self):
        ev = Evidence(id="evi_x", description="a" * 25, source_text="q")
        assert ev.source_group is None
        assert ev.source_genre is None
        assert ev.date_confidence is None
        assert ev.trace_production_relevance is None

    def test_source_genre_accepts_valid_literals(self):
        for genre in (
            "overview", "primary_document", "speech", "legal_constitutional",
            "memoir", "parliamentary_record", "secondary_analysis", "news_dispatch", "other",
        ):
            ev = Evidence(id="evi_x", description="a" * 25, source_text="q", source_genre=genre)
            assert ev.source_genre == genre

    def test_source_genre_rejects_unknown_value(self):
        with pytest.raises(Exception):
            Evidence(id="evi_x", description="a" * 25, source_text="q", source_genre="gossip")  # type: ignore[arg-type]

    def test_date_confidence_accepts_valid_literals(self):
        for dc in ("high", "medium", "low"):
            ev = Evidence(id="evi_x", description="a" * 25, source_text="q", date_confidence=dc)
            assert ev.date_confidence == dc

    def test_date_confidence_rejects_unknown_value(self):
        with pytest.raises(Exception):
            Evidence(id="evi_x", description="a" * 25, source_text="q", date_confidence="uncertain")  # type: ignore[arg-type]

    def test_trace_production_relevance_accepts_valid_literals(self):
        for tpr in ("direct", "indirect", "background"):
            ev = Evidence(id="evi_x", description="a" * 25, source_text="q", trace_production_relevance=tpr)
            assert ev.trace_production_relevance == tpr

    def test_trace_production_relevance_rejects_unknown_value(self):
        with pytest.raises(Exception):
            Evidence(id="evi_x", description="a" * 25, source_text="q", trace_production_relevance="unknown")  # type: ignore[arg-type]

    def test_source_group_is_free_text(self):
        ev = Evidence(id="evi_x", description="a" * 25, source_text="q", source_group="Primary sources section")
        assert ev.source_group == "Primary sources section"

    def test_all_new_fields_populated(self):
        ev = Evidence(
            id="evi_x",
            description="a" * 25,
            source_text="q",
            source_group="Main text",
            source_genre="primary_document",
            date_confidence="high",
            trace_production_relevance="direct",
        )
        assert ev.source_group == "Main text"
        assert ev.source_genre == "primary_document"
        assert ev.date_confidence == "high"
        assert ev.trace_production_relevance == "direct"

    def test_roundtrip_json_preserves_new_fields(self):
        ev = Evidence(
            id="evi_x",
            description="a" * 25,
            source_text="q",
            source_group="Background",
            source_genre="overview",
            date_confidence="medium",
            trace_production_relevance="background",
        )
        restored = Evidence.model_validate_json(ev.model_dump_json())
        assert restored.source_group == "Background"
        assert restored.source_genre == "overview"
        assert restored.date_confidence == "medium"
        assert restored.trace_production_relevance == "background"

    def test_old_evidence_without_new_fields_loads_cleanly(self):
        """Backward compat: result.json from before Slice 3 has no new fields."""
        old_json = '{"id": "evi_old", "description": "' + "a" * 25 + '", "source_text": "q"}'
        ev = Evidence.model_validate_json(old_json)
        assert ev.source_group is None
        assert ev.source_genre is None
        assert ev.date_confidence is None
        assert ev.trace_production_relevance is None

    def test_extraction_prompt_includes_source_provenance_metadata_section(self):
        captured: list[str] = []

        def _capture(prompt, schema, **kwargs):
            captured.append(prompt)
            return _mock_extraction_call(prompt, schema, **kwargs)

        with patch("pt.pass_extract.call_llm", side_effect=_capture):
            run_extract(_source_text(), trace_id="slice3-prompt-contract")

        prompt = captured[0].lower()
        assert "source provenance metadata" in prompt
        assert "source_genre" in prompt
        assert "trace_production_relevance" in prompt
        assert "date_confidence" in prompt
        assert "normalized_year" in prompt
        assert "source_group" in prompt

    def test_extraction_prompt_explains_trace_production_relevance_values(self):
        captured: list[str] = []

        def _capture(prompt, schema, **kwargs):
            captured.append(prompt)
            return _mock_extraction_call(prompt, schema, **kwargs)

        with patch("pt.pass_extract.call_llm", side_effect=_capture):
            run_extract(_source_text(), trace_id="slice3-trace-values")

        prompt = captured[0].lower()
        assert "'direct'" in prompt or "direct" in prompt
        assert "'indirect'" in prompt or "indirect" in prompt
        assert "'background'" in prompt or "background" in prompt


class TestSourceGenreType:
    def test_all_genre_values_are_valid_literals(self):
        valid: list[SourceGenre] = [
            "overview", "primary_document", "speech", "legal_constitutional",
            "memoir", "parliamentary_record", "secondary_analysis", "news_dispatch", "other",
        ]
        for genre in valid:
            ev = Evidence(id="evi_g", description="a" * 25, source_text="q", source_genre=genre)
            assert ev.source_genre == genre


class TestDateConfidenceType:
    def test_all_confidence_values(self):
        for val in ("high", "medium", "low"):
            ev = Evidence(id="evi_d", description="a" * 25, source_text="q", date_confidence=val)  # type: ignore[arg-type]
            assert ev.date_confidence == val


class TestTraceProductionRelevanceType:
    def test_all_relevance_values(self):
        for val in ("direct", "indirect", "background"):
            ev = Evidence(id="evi_t", description="a" * 25, source_text="q", trace_production_relevance=val)  # type: ignore[arg-type]
            assert ev.trace_production_relevance == val


# ── Slice 6: Source-Design / Observability-Weighted Absence ──────────

def _absence_eval(**kwargs) -> AbsenceEvaluation:
    return AbsenceEvaluation(  # type: ignore[call-overload]
        hypothesis_id=kwargs.get("hypothesis_id", "h1"),
        prediction_id=kwargs.get("prediction_id", "pred_h1_1"),
        missing_evidence=kwargs.get("missing_evidence", "No evidence of X found"),
        reasoning=kwargs.get("reasoning", "The text covers this period comprehensively"),
        severity=kwargs.get("severity", "notable"),
        would_be_extractable=kwargs.get("would_be_extractable", True),
        expected_source_genre=kwargs.get("expected_source_genre", None),
        expected_source_location=kwargs.get("expected_source_location", None),
    )


class TestAbsenceAcquisitionFields:
    """New fields on AbsenceEvaluation: expected_source_genre + expected_source_location."""

    def test_defaults_to_none(self):
        ae = _absence_eval()
        assert ae.expected_source_genre is None
        assert ae.expected_source_location is None

    def test_expected_source_genre_accepts_all_valid_literals(self):
        valid: list[SourceGenre] = [
            "overview", "primary_document", "speech", "legal_constitutional",
            "memoir", "parliamentary_record", "secondary_analysis", "news_dispatch", "other",
        ]
        for genre in valid:
            ae = _absence_eval(expected_source_genre=genre)
            assert ae.expected_source_genre == genre

    def test_expected_source_genre_rejects_invalid(self):
        with pytest.raises(Exception):
            _absence_eval(expected_source_genre="blog_post")  # type: ignore[arg-type]

    def test_expected_source_location_stores_string(self):
        ae = _absence_eval(
            expected_source_genre="parliamentary_record",
            expected_source_location="Minutes of the Conseil des Cinq-Cents, 1799",
        )
        assert ae.expected_source_location == "Minutes of the Conseil des Cinq-Cents, 1799"

    def test_roundtrip_preserves_both_fields(self):
        ae = _absence_eval(
            expected_source_genre="primary_document",
            expected_source_location="Napoleon's private correspondence, Archives nationales",
        )
        restored = AbsenceEvaluation.model_validate_json(ae.model_dump_json())
        assert restored.expected_source_genre == "primary_document"
        assert restored.expected_source_location == ae.expected_source_location

    def test_backward_compat_old_absence_without_new_fields_loads_cleanly(self):
        """Old result.json AbsenceEvaluation without new fields parses without error."""
        old_style = {
            "hypothesis_id": "h1",
            "prediction_id": "pred_h1_1",
            "missing_evidence": "No military order found",
            "reasoning": "The text would mention this",
            "severity": "damaging",
            "would_be_extractable": True,
        }
        ae = AbsenceEvaluation.model_validate(old_style)
        assert ae.expected_source_genre is None
        assert ae.expected_source_location is None

    def test_genre_independent_of_extractability(self):
        """expected_source_genre should be populated even when would_be_extractable=False."""
        ae = _absence_eval(
            would_be_extractable=False,
            expected_source_genre="primary_document",
            expected_source_location="Police surveillance dossiers, not available in this overview",
        )
        assert ae.would_be_extractable is False
        assert ae.expected_source_genre == "primary_document"

    def test_prompt_contract_includes_expected_source_genre(self):
        """Pass 3b prompt must mention expected_source_genre to instruct the LLM."""
        import os
        prompt_path = os.path.join(
            os.path.dirname(__file__), "..", "pt", "prompts", "pass3b_absence.yaml"
        )
        with open(prompt_path) as f:
            content = f.read()
        assert "expected_source_genre" in content, (
            "Pass 3b prompt must instruct the LLM to populate expected_source_genre"
        )
        # Guard the critical disambiguation: expected_source_genre is the SOURCE TO ACQUIRE,
        # not the genre of the current input text. If this phrase disappears, the LLM will
        # misinterpret the field and populate it with the current corpus genre instead.
        assert "SOURCE TO ACQUIRE" in content or "NOT the current text" in content, (
            "Pass 3b prompt must clarify that expected_source_genre is the genre of the "
            "source to acquire, not the genre of the current input text. "
            "Expected phrase: 'SOURCE TO ACQUIRE' or 'NOT the current text'"
        )

    def test_prompt_contract_includes_expected_source_location(self):
        """Pass 3b prompt must mention expected_source_location to instruct the LLM."""
        import os
        prompt_path = os.path.join(
            os.path.dirname(__file__), "..", "pt", "prompts", "pass3b_absence.yaml"
        )
        with open(prompt_path) as f:
            content = f.read()
        assert "expected_source_location" in content, (
            "Pass 3b prompt must instruct the LLM to populate expected_source_location"
        )


# --- Plan 049: scan-noise-tolerant quote location ------------------------------
# Ported from the 2026-09-24 CONTROL-002 document-57 canary work.

from pt.pass_extract import locate_scan_tolerant_quote  # noqa: E402

# Verbatim lines from CONTROL-002 corpus A document 57 (OCR'd CIA scan).
_SCAN_SPAN = (
    "Am.bassador Bohlen warned against any action against Cuba, \n"
    "particularly an air strike without warning, stating such would be \n"
    "divisive with all Alli.es and subject us to criticism throughout the \n"
    "very jmportant military significance. McNamara took issue claining \n"
    "that the military equation would not be changed by the appearance of \n"
    "these missiles."
)


@pytest.mark.plans(49)
def test_scan_tolerant_quote_ignores_in_word_punctuation_and_returns_source_text():
    located = locate_scan_tolerant_quote(
        "Ambassador Bohlen warned against any action against Cuba", _SCAN_SPAN
    )
    assert located == "Am.bassador Bohlen warned against any action against Cuba"


@pytest.mark.plans(49)
def test_scan_tolerant_quote_accepts_a_few_ocr_letter_substitutions():
    located = locate_scan_tolerant_quote(
        "McNamara took issue claiming that the military equation would not be changed",
        _SCAN_SPAN,
    )
    assert located is not None
    assert located.startswith("McNamara took issue claining")


@pytest.mark.plans(49)
def test_scan_tolerant_quote_rejects_a_paraphrase():
    assert (
        locate_scan_tolerant_quote(
            "Bohlen cautioned that attacking Cuba without notice would split the allies",
            _SCAN_SPAN,
        )
        is None
    )


@pytest.mark.plans(49)
def test_short_quote_gets_no_fuzzy_tolerance():
    assert locate_scan_tolerant_quote("Bohlen warmed", _SCAN_SPAN) is None


@pytest.mark.plans(49)
def test_materialized_scan_quote_is_the_verbatim_span_text():
    source_spans = {"span_c01_001": _SCAN_SPAN}
    response_model = _extraction_response_model(source_spans, None)
    response = response_model.model_validate(
        {
            "summary": "Bohlen warned against a strike.",
            "evidence": [
                {
                    "id": "evi_bohlen",
                    "description": "Bohlen warned against an unannounced strike.",
                    "source_span_id": "span_c01_001",
                    "source_quote": "Ambassador Bohlen warned against any action against Cuba",
                }
            ],
        }
    )
    result = _materialize_inventory(response, source_spans)

    assert result.evidence[0].source_quote == (
        "Am.bassador Bohlen warned against any action against Cuba"
    )
    assert result.source_anchor_exclusions == []
