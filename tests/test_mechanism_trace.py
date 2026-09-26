"""Typed temporal mechanism DAG and integrity tests."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from pt.causal_report import mechanism_graph_data, render_mechanism_trace
from pt.pass_mechanism import (
    _bounded_mechanism_messages,
    _render_mechanism_messages,
    _response_model,
    require_mechanism_trace_integrity,
    run_mechanism_trace,
)
from pt.schemas import (
    Evidence,
    ExtractionResult,
    Hypothesis,
    HypothesisSpace,
    MechanismEdgeAssessment,
    MechanismStage,
    MechanismTraceResult,
    Prediction,
)
from test_pipeline_integration import (
    _make_accepted_discriminator_resolution,
    _make_adequate_partition,
    _make_extraction,
    _make_hypothesis_space,
    _make_mechanism_trace,
    _make_testing,
)


def test_repair_prompt_does_not_cap_audited_stage_splits_at_eight() -> None:
    prompt = " ".join(
        Path("pt/prompts/pass_mechanism_trace.yaml")
        .read_text(encoding="utf-8")
        .lower()
        .split()
    )

    assert "initial candidate" in prompt
    assert "even when that exceeds 8" in prompt
    assert "initial 3-8 stage target does not apply to a repair candidate" in prompt
    assert "do not recombine them later in the dag to stay at eight stages" in prompt
    assert "repeating an id inside one object's list adds no support" in prompt
    assert "edge `reasoning` is publication prose, not an audit diagnosis" in prompt
    assert "state only positive historical propositions" in prompt
    assert "put analytical uncertainty in `status`" in prompt


def _extraction() -> ExtractionResult:
    return ExtractionResult(
        summary="Fixture",
        evidence=[
            Evidence(id="e1", description="Initiation", source_text="Initiation"),
            Evidence(id="e2", description="Resistance", source_text="Resistance"),
            Evidence(id="e3", description="Coercion", source_text="Coercion"),
        ],
    )


def _space() -> HypothesisSpace:
    return HypothesisSpace(
        research_question="Why did the outcome occur?",
        hypotheses=[
            Hypothesis(
                id="h1",
                description="Civilian implementation account.",
                source="generated",
                generation_rationale="Fixture rival.",
                theoretical_basis="Coalition theory.",
                causal_mechanism="Civilian initiation leads to implementation.",
                observable_predictions=[
                    Prediction(id="p1", description="Civilian control persists.")
                ],
            ),
            Hypothesis(
                id="h2",
                description="Coercive conversion account.",
                source="generated",
                generation_rationale="Fixture rival.",
                theoretical_basis="Crisis conversion theory.",
                causal_mechanism="Resistance followed by coercion changes control.",
                observable_predictions=[
                    Prediction(id="p2", description="Control changes after coercion.")
                ],
            ),
        ],
    )


def _trace() -> MechanismTraceResult:
    return MechanismTraceResult(
        stages=[
            MechanismStage(
                stage_id="s1",
                sequence_index=1,
                label="Initiation",
                description="Civilian initiation is observed.",
                stage_type="initiation",
                status="observed",
                evidence_ids=["e1"],
                prediction_ids=["p1"],
                hypothesis_ids=["h1"],
            ),
            MechanismStage(
                stage_id="s2",
                sequence_index=2,
                label="Resistance",
                description="Resistance is observed.",
                stage_type="decision",
                status="observed",
                evidence_ids=["e2"],
                prediction_ids=["p2"],
                hypothesis_ids=["h1", "h2"],
            ),
            MechanismStage(
                stage_id="s3",
                sequence_index=3,
                label="Coercive closure",
                description="Coercive closure is observed.",
                stage_type="implementation",
                status="observed",
                evidence_ids=["e3"],
                prediction_ids=["p2"],
                hypothesis_ids=["h2"],
            ),
            MechanismStage(
                stage_id="s4",
                sequence_index=4,
                label="Contested control implications",
                description=(
                    "The corpus observes coercive closure while its control "
                    "implications remain unresolved."
                ),
                stage_type="outcome",
                status="unresolved",
                evidence_ids=["e3"],
                prediction_ids=["p1", "p2"],
                hypothesis_ids=["h1", "h2"],
            ),
        ],
        edges=[
            MechanismEdgeAssessment(
                edge_id="edge_1",
                source_stage_id="s1",
                target_stage_id="s2",
                relationship="Initiation preceded resistance.",
                status="observed_sequence",
                evidence_ids=["e1", "e2"],
                hypothesis_ids=["h1", "h2"],
                reasoning="The corpus directly narrates this order but not unique causation.",
            ),
            MechanismEdgeAssessment(
                edge_id="edge_2",
                source_stage_id="s2",
                target_stage_id="s3",
                relationship="Resistance was closed by coercion.",
                status="supported_causal_link",
                evidence_ids=["e2", "e3"],
                hypothesis_ids=["h2"],
                reasoning="The source directly links the failed proceedings to coercive clearance.",
            ),
            MechanismEdgeAssessment(
                edge_id="edge_3",
                source_stage_id="s3",
                target_stage_id="s4",
                relationship="Coercion may have changed later control.",
                status="unresolved_link",
                evidence_ids=[],
                hypothesis_ids=["h1", "h2"],
                reasoning="The accepted corpus does not observe post-crisis allocation.",
                missing_test="Compare pre-crisis plans with post-crisis powers and appointments.",
            ),
        ],
        established_summary="The corpus observes initiation, resistance, and coercive closure.",
        unresolved_summary="The effect of coercion on later control remains unresolved.",
    )


def test_valid_temporal_mechanism_trace_passes_integrity() -> None:
    trace = _trace()
    assert require_mechanism_trace_integrity(trace, _extraction(), _space()) is trace


def test_mechanism_graph_preserves_every_typed_node_edge_and_status() -> None:
    trace = _trace()

    nodes, edges = mechanism_graph_data(trace)

    assert [node["id"] for node in nodes] == ["s1", "s2", "s3", "s4"]
    assert {edge["id"] for edge in edges} == {"edge_1", "edge_2", "edge_3"}
    assert {(edge["from"], edge["to"]) for edge in edges} == {
        ("s1", "s2"),
        ("s2", "s3"),
        ("s3", "s4"),
    }
    by_id = {edge["id"]: edge for edge in edges}
    assert by_id["edge_1"]["label"] == "sequence"
    assert by_id["edge_2"]["label"] == "causal"
    assert by_id["edge_2"]["width"] == 4
    assert by_id["edge_3"]["label"] == "unresolved"
    assert by_id["edge_3"]["dashes"] == [5, 5]
    assert by_id["edge_3"]["missing_test"].startswith("Compare pre-crisis")
    assert nodes[0]["x"] < nodes[1]["x"] < nodes[2]["x"] < nodes[3]["x"]
    assert all(node["fixed"] == {"x": True, "y": True} for node in nodes)


def test_mechanism_report_leads_with_graph_and_retains_text_equivalent() -> None:
    html = render_mechanism_trace(_trace())

    assert 'id="mechanism-network"' in html
    assert 'id="mechanism-nodes-data"' in html
    assert 'id="mechanism-edges-data"' in html
    assert "Fit entire DAG" in html
    assert "Fit every reviewed mechanism stage and transition inside the canvas." in html
    assert "Zoom out while preserving the current graph center." in html
    assert html.index('id="mechanism-network"') < html.index(
        "Text timeline and stage evidence"
    )
    assert "Initiation preceded resistance." in html


def test_mechanism_graph_script_data_cannot_close_its_container() -> None:
    trace = _trace().model_copy(deep=True)
    trace.stages[0].label = "Observed </script><script>alert(1)</script> stage"

    html = render_mechanism_trace(trace)

    assert "</script><script>alert(1)</script>" not in html
    assert "\\u003c/script>\\u003cscript>alert(1)\\u003c/script>" in html


def test_stage_requires_evidence() -> None:
    with pytest.raises(
        ValidationError,
        match="mechanism stage requires accepted-corpus evidence",
    ):
        MechanismStage(
            stage_id="s1",
            sequence_index=1,
            label="Observed stage",
            description="Claimed as observed without a trace.",
            stage_type="decision",
            status="observed",
            evidence_ids=[],
            prediction_ids=["p1"],
            hypothesis_ids=["h1"],
        )


def test_unresolved_stage_still_requires_observed_evidence() -> None:
    with pytest.raises(
        ValidationError,
        match="mechanism stage requires accepted-corpus evidence",
    ):
        MechanismStage(
            stage_id="s_missing",
            sequence_index=1,
            label="Missing private plan",
            description="A predicted private plan is not observed by the corpus.",
            stage_type="decision",
            status="unresolved",
            evidence_ids=[],
            prediction_ids=["p1"],
            hypothesis_ids=["h1"],
        )


def test_evidenced_unresolved_stage_is_valid() -> None:
    stage = MechanismStage(
        stage_id="s_contested",
        sequence_index=1,
        label="Contested decision",
        description="The decision is observed but its control remains unresolved.",
        stage_type="decision",
        status="unresolved",
        evidence_ids=["e1"],
        prediction_ids=["p1"],
        hypothesis_ids=["h1"],
    )

    assert stage.status == "unresolved"
    assert stage.evidence_ids == ["e1"]


def test_mechanism_response_schema_requires_stage_evidence() -> None:
    schema = _response_model(_extraction(), _space()).model_json_schema()
    stage_schema = schema["$defs"]["MechanismStageResponse"]

    assert "evidence_ids" in stage_schema["required"]
    assert stage_schema["properties"]["evidence_ids"]["minItems"] == 1


def test_mechanism_response_schema_keeps_reference_ids_out_of_provider_enums() -> None:
    schema = _response_model(_extraction(), _space()).model_json_schema()
    stage_schema = schema["$defs"]["MechanismStageResponse"]
    edge_schema = schema["$defs"]["MechanismEdgeResponse"]

    assert "enum" not in stage_schema["properties"]["evidence_ids"]["items"]
    assert "enum" not in stage_schema["properties"]["prediction_ids"]["items"]
    assert "enum" not in stage_schema["properties"]["hypothesis_ids"]["items"]
    assert "enum" not in edge_schema["properties"]["evidence_ids"]["items"]
    assert "enum" not in edge_schema["properties"]["hypothesis_ids"]["items"]


def test_mechanism_edge_relationship_accepts_concise_semantic_labels() -> None:
    edge = MechanismEdgeAssessment(
        edge_id="edge_short",
        source_stage_id="s1",
        target_stage_id="s2",
        relationship="led to",
        status="observed_sequence",
        evidence_ids=["e1"],
        hypothesis_ids=["h1"],
        reasoning="The accepted corpus records this temporal succession.",
    )
    schema = _response_model(_extraction(), _space()).model_json_schema()
    response_edge = schema["$defs"]["MechanismEdgeResponse"]

    assert edge.relationship == "led to"
    assert response_edge["properties"]["relationship"]["minLength"] == 1


def test_mechanism_edge_relationship_rejects_blank_text() -> None:
    with pytest.raises(ValidationError, match="relationship must not be blank"):
        MechanismEdgeAssessment(
            edge_id="edge_blank",
            source_stage_id="s1",
            target_stage_id="s2",
            relationship=" ",
            status="observed_sequence",
            evidence_ids=["e1"],
            hypothesis_ids=["h1"],
            reasoning="The accepted corpus records this temporal succession.",
        )


def test_asserted_edge_requires_evidence() -> None:
    with pytest.raises(ValidationError, match="non-unresolved mechanism edge requires evidence"):
        MechanismEdgeAssessment(
            edge_id="edge_1",
            source_stage_id="s1",
            target_stage_id="s2",
            relationship="Unsupported causal assertion.",
            status="supported_causal_link",
            evidence_ids=[],
            hypothesis_ids=["h1"],
            reasoning="No source-grounded trace is supplied for this assertion.",
        )


def test_unresolved_edge_requires_missing_test() -> None:
    with pytest.raises(ValidationError, match="missing_test"):
        MechanismEdgeAssessment(
            edge_id="edge_1",
            source_stage_id="s1",
            target_stage_id="s2",
            relationship="Unresolved transition.",
            status="unresolved_link",
            evidence_ids=[],
            hypothesis_ids=["h1"],
            reasoning="The corpus cannot adjudicate this transition.",
        )


def test_integrity_rejects_backward_edge() -> None:
    trace = _trace()
    trace.edges[0].source_stage_id = "s3"
    trace.edges[0].target_stage_id = "s1"
    with pytest.raises(ValueError, match="must point forward"):
        require_mechanism_trace_integrity(trace, _extraction(), _space())


def test_integrity_rejects_unknown_evidence() -> None:
    trace = _trace()
    trace.edges[0].evidence_ids.append("e_unknown")
    with pytest.raises(ValueError, match="unknown evidence"):
        require_mechanism_trace_integrity(trace, _extraction(), _space())


def test_integrity_rejects_control_characters_in_model_text() -> None:
    trace = _trace()
    trace.stages[0].description = "R\x151derer brokered the arrangement."

    with pytest.raises(ValueError, match="invalid control characters"):
        require_mechanism_trace_integrity(trace, _extraction(), _space())


def test_integrity_requires_edge_coverage_for_every_hypothesis() -> None:
    trace = _trace()
    for edge in trace.edges:
        edge.hypothesis_ids = [item for item in edge.hypothesis_ids if item != "h1"]
    with pytest.raises(ValueError, match="hypotheses without mechanism edges"):
        require_mechanism_trace_integrity(trace, _extraction(), _space())


def test_mechanism_pass_rejects_stale_discriminator_audit_before_llm() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )
    testing.evidence_likelihoods[0].justification += " Tampered after audit."

    with patch("pt.pass_mechanism.call_llm") as call_llm:
        with pytest.raises(ValueError, match="stale for the testing artifact"):
            run_mechanism_trace(
                extraction,
                hypothesis_space,
                partition_audit,
                testing,
                resolution,
            )

    call_llm.assert_not_called()


def test_mechanism_trace_receives_non_evidentiary_source_scope() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )

    with patch(
        "pt.pass_mechanism.call_llm",
        return_value=_make_mechanism_trace(),
    ) as call:
        run_mechanism_trace(
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
            resolution,
            source_scope_context=(
                "class=scholarly archival analysis with transcribed primary excerpts"
            ),
        )

    prompt = call.call_args.args[0]
    assert "Non-evidentiary source-scope context" in prompt
    assert "scholarly archival analysis with transcribed primary excerpts" in prompt
    assert "create a stage, edge, evidence citation" in prompt
    assert '"source_group"' in prompt
    assert '"source_genre"' in prompt
    assert "Every historical and institutional characterization must be entailed" in prompt
    assert "at most one edge for any ordered" in prompt
    assert "do not emit a separate" in prompt


def test_mechanism_transport_preserves_historical_prompt_when_safe() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )
    expected = _render_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        resolution,
        critic_context=None,
        source_scope_context=None,
    )

    observed, compacted = _bounded_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        resolution,
        critic_context=None,
        source_scope_context=None,
    )

    assert compacted is False
    assert observed == expected


def test_mechanism_transport_bounds_repeated_evidence_and_testing_prose() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )
    for index, item in enumerate(extraction.evidence, start=1):
        item.source_span_id = f"span_{index}"
        item.source_quote = f"UNIQUE_QUOTE_{index}_" + ("Q" * 5_000)
    for item in testing.evidence_likelihoods:
        item.justification = "UNIQUE_TESTING_PROSE_" + ("J" * 5_000)
    compact = _render_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        resolution,
        critic_context=None,
        source_scope_context=None,
        bounded_transport=True,
    )

    observed, compacted = _bounded_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        resolution,
        critic_context=None,
        source_scope_context=None,
        max_chars=len(compact[0]["content"]),
    )

    assert compacted is True
    prompt = observed[0]["content"]
    assert all(item.id in prompt for item in extraction.evidence)
    assert all(item.source_span_id in prompt for item in extraction.evidence)
    assert "UNIQUE_QUOTE_" not in prompt
    assert "UNIQUE_TESTING_PROSE_" not in prompt
    assert "Complete discriminator decision inventory" in prompt


def test_mechanism_transport_fails_locally_if_compact_context_is_still_oversized() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )

    with pytest.raises(ValueError, match="hierarchical mechanism batching is required"):
        _bounded_mechanism_messages(
            extraction,
            hypothesis_space,
            testing,
            resolution,
            critic_context=None,
            source_scope_context=None,
            max_chars=20,
        )


def test_domain_repair_preserves_candidate_and_exact_error(tmp_path: Path) -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )
    invalid = _make_mechanism_trace().model_copy(deep=True)
    duplicate = invalid.edges[0].model_copy(deep=True)
    duplicate.edge_id = "duplicate_pair"
    duplicate.relationship = "A distinct description of the same transition."
    invalid.edges.append(duplicate)
    repaired = _make_mechanism_trace()
    prompts: list[str] = []

    def fake_call_llm(prompt, response_model, **kwargs):
        prompts.append(prompt)
        return invalid if len(prompts) == 1 else repaired

    with patch("pt.pass_mechanism.call_llm", side_effect=fake_call_llm):
        result = run_mechanism_trace(
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
            resolution,
            trace_id="preserved-candidate",
            validation_repair_attempts=1,
            validation_artifact_dir=tmp_path,
        )

    assert result == repaired
    assert len(prompts) == 2
    assert "passed the provider's native JSON Schema boundary" in prompts[1]
    assert "mechanism trace contains duplicate stage transitions" in prompts[1]
    assert '"edge_id": "duplicate_pair"' in prompts[1]
    assert "Preserve every stage, edge, evidence mapping" in prompts[1]
    artifact = json.loads(
        (tmp_path / "preserved-candidate_validation_attempt_01.json").read_text(
            encoding="utf-8"
        )
    )
    assert artifact["status"] == "domain_validation_failed"
    assert "duplicate stage transitions" in artifact["error"]
    assert artifact["candidate"]["edges"][-1]["edge_id"] == "duplicate_pair"


def test_repeated_reference_ids_are_deduplicated_with_audit_artifact(
    tmp_path: Path,
) -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )
    candidate = _make_mechanism_trace().model_copy(deep=True)
    repeated_id = candidate.edges[0].evidence_ids[-1]
    candidate.edges[0].evidence_ids.append(repeated_id)

    with patch("pt.pass_mechanism.call_llm", return_value=candidate) as call:
        result = run_mechanism_trace(
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
            resolution,
            trace_id="duplicate-reference",
            validation_repair_attempts=1,
            validation_artifact_dir=tmp_path,
        )

    assert call.call_count == 1
    assert result.edges[0].evidence_ids == list(
        dict.fromkeys(candidate.edges[0].evidence_ids)
    )
    artifact = json.loads(
        (tmp_path / "duplicate-reference_validation_attempt_01.json").read_text(
            encoding="utf-8"
        )
    )
    assert artifact["status"] == "deterministic_reference_deduplication"
    assert artifact["normalizations"] == [
        {
            "path": "edges[0].evidence_ids",
            "removed_repeated_ids": [repeated_id],
        }
    ]
    assert artifact["candidate"]["edges"][0]["evidence_ids"][-1] == repeated_id
    assert artifact["normalized_candidate"]["edges"][0]["evidence_ids"].count(
        repeated_id
    ) == 1


def test_mechanism_repair_prompt_requires_exact_constraint_grounding() -> None:
    extraction = _make_extraction()
    hypothesis_space = _make_hypothesis_space()
    partition_audit = _make_adequate_partition()
    testing = _make_testing()
    resolution = _make_accepted_discriminator_resolution(
        extraction,
        hypothesis_space,
        testing,
        partition_audit,
    )

    with patch(
        "pt.pass_mechanism.call_llm",
        return_value=_make_mechanism_trace(),
    ) as call:
        run_mechanism_trace(
            extraction,
            hypothesis_space,
            partition_audit,
            testing,
            resolution,
            critic_context='{"constraint_id":"mrc_fixture"}',
        )

    prompt = call.call_args.args[0]
    normalized_prompt = " ".join(prompt.split())
    assert "mrc_fixture" in prompt
    assert "every exact `evidence_id` and `prediction_id`" in prompt
    assert "omitted listed IDs make the repair unsatisfied" in normalized_prompt
    assert "When the ledger contains an `enforce_terminal_constraint`" in prompt
    assert "emit only `observed` stages" in normalized_prompt
