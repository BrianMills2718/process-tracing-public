"""Hash-bound, description-only mechanism repair tests."""

from pathlib import Path
from unittest.mock import patch as mock_patch

import pytest
from pydantic import ValidationError

from pt.pass_mechanism_audit import (
    apply_mechanism_critique,
    build_mechanism_repair_context,
    mechanism_trace_sha256,
    require_mechanism_audit_integrity,
)
from pt.pass_mechanism_patch import (
    apply_mechanism_stage_description_patch,
    compose_mechanism_stage_description_patch_critique,
    incident_edge_ids,
    mechanism_critique_sha256,
    mechanism_stage_description_patch_sha256,
    mechanism_stage_judgment_sha256,
    mechanism_stage_sha256,
    run_mechanism_stage_description_patch,
)
from pt.pass_mechanism_graph_patch import (
    apply_mechanism_graph_patch,
    compose_mechanism_graph_patch_critique,
    mechanism_graph_patch_sha256,
    mechanism_omission_finding_sha256,
)
from pt.mechanism_repair import resolve_mechanism_audit
from pt.schemas import (
    MechanismAuditAttempt,
    MechanismAuditResolution,
    MechanismEdgeAssessment,
    MechanismEdgeJudgment,
    MechanismGraphPatch,
    MechanismGraphPatchCritique,
    MechanismGraphPatchTransitionInsertion,
    MechanismOmissionFinding,
    MechanismRepairConstraintJudgment,
    MechanismStageDescriptionPatch,
    MechanismStageDescriptionPatchCritique,
    MechanismStageDescriptionPatchOperation,
    MechanismStageJudgment,
)
from test_mechanism_audit import _critique
from test_mechanism_trace import _extraction, _space, _trace
from test_pipeline_integration import (
    _make_accepted_discriminator_resolution,
    _make_adequate_partition,
    _make_extraction,
    _make_hypothesis_space,
    _make_testing,
)


def _haitian_shaped_material_critique():
    critique = _critique()
    critique.stage_judgments[1] = MechanismStageJudgment(
        stage_id="s2",
        disposition="material_revision_required",
        reasoning=(
            "The description overgeneralizes the location and reverses which "
            "actor withdrew after shortages."
        ),
        recommendation=(
            "Limit the claim geographically and identify the observed actor "
            "that withdrew."
        ),
        evidence_ids=["e2"],
        prediction_ids=["p2"],
    )
    critique.stage_judgments[2] = MechanismStageJudgment(
        stage_id="s3",
        disposition="material_revision_required",
        reasoning=(
            "The description attributes a surrender action to an actor not "
            "supported by the cited evidence."
        ),
        recommendation="Remove the unsupported actor-level surrender assertion.",
        evidence_ids=["e3"],
        prediction_ids=["p2"],
    )
    return critique


def _description_patch(trace, critique) -> MechanismStageDescriptionPatch:
    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    judgment_by_id = {
        judgment.stage_id: judgment for judgment in critique.stage_judgments
    }
    replacements = {
        "s2": (
            "Resistance is observed, and the cited record identifies the "
            "withdrawing actor without extending the event geographically."
        ),
        "s3": "Coercive closure is observed without the unsupported surrender actor.",
    }
    return MechanismStageDescriptionPatch(
        base_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        source_critique_sha256=mechanism_critique_sha256(critique),
        operations=[
            MechanismStageDescriptionPatchOperation(
                stage_id=stage_id,
                expected_stage_sha256=mechanism_stage_sha256(stage_by_id[stage_id]),
                source_judgment_sha256=mechanism_stage_judgment_sha256(
                    judgment_by_id[stage_id]
                ),
                replacement_description=description,
            )
            for stage_id, description in replacements.items()
        ],
    )


def _focused_acceptance(trace, source_critique, patch, repair_context):
    target_ids = {operation.stage_id for operation in patch.operations}
    incident_ids = set(incident_edge_ids(trace, target_ids))
    affected_constraints = [
        constraint
        for constraint in repair_context.constraints
        if constraint.constraint_type == "resolve_material_finding"
        and constraint.target_id in target_ids
    ]
    return MechanismStageDescriptionPatchCritique(
        patch_sha256=mechanism_stage_description_patch_sha256(patch),
        patched_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        stage_judgments=[
            MechanismStageJudgment(
                stage_id=stage_id,
                disposition="accepted",
                reasoning=(
                    "The revised description is limited to the exact supplied evidence."
                ),
                recommendation="Retain the revised description.",
            )
            for stage_id in sorted(target_ids)
        ],
        incident_edge_judgments=[
            judgment.model_copy(deep=True)
            for judgment in source_critique.edge_judgments
            if judgment.edge_id in incident_ids
        ],
        repair_constraint_judgments=[
            MechanismRepairConstraintJudgment(
                constraint_id=constraint.constraint_id,
                disposition="satisfied",
                satisfied_by_stage_ids=[constraint.target_id],
                satisfied_by_edge_ids=[],
                reasoning=(
                    "The revised stage removes the rejected proposition while "
                    "retaining the exact required grounding."
                ),
            )
            for constraint in affected_constraints
        ],
        recommended_established_summary=trace.established_summary,
        recommended_unresolved_summary=trace.unresolved_summary,
        overall_assessment=(
            "Both targeted descriptions are source-bounded and all incident "
            "edge interpretations remain conservative."
        ),
    )


def _source_attempt(trace, critique) -> MechanismAuditAttempt:
    return MechanismAuditAttempt(
        attempt=1,
        action="initial_audit",
        reviewer_model="fixture-auditor",
        candidate_mechanism_trace=trace,
        candidate_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        critique=critique,
    )


def _mixed_material_critique():
    critique = _critique()
    critique.stage_judgments[1] = MechanismStageJudgment(
        stage_id="s2",
        disposition="material_revision_required",
        reasoning="The description adds an actor action absent from the cited source.",
        recommendation="Limit the stage to the observed resistance event.",
        evidence_ids=["e2"],
        prediction_ids=["p2"],
    )
    critique.omission_findings = [
        MechanismOmissionFinding(
            finding_id="omit_resistance_to_control",
            severity="material",
            target_type="transition",
            grounding="directly_observed",
            description=(
                "The corpus directly records a transition from resistance to the "
                "later contested control situation."
            ),
            evidence_ids=["e2", "e3"],
            hypothesis_ids=["h1", "h2"],
            prediction_ids=["p1", "p2"],
            recommendation=(
                "Insert the observed sequence between the existing resistance and "
                "contested-control stages without asserting causation."
            ),
        )
    ]
    return critique


def _graph_patch(trace, critique) -> MechanismGraphPatch:
    stage = next(item for item in trace.stages if item.stage_id == "s2")
    judgment = next(
        item for item in critique.stage_judgments if item.stage_id == "s2"
    )
    finding = critique.omission_findings[0]
    return MechanismGraphPatch(
        base_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        source_critique_sha256=mechanism_critique_sha256(critique),
        stage_operations=[
            MechanismStageDescriptionPatchOperation(
                stage_id="s2",
                expected_stage_sha256=mechanism_stage_sha256(stage),
                source_judgment_sha256=mechanism_stage_judgment_sha256(judgment),
                replacement_description=(
                    "The accepted source directly records the resistance event."
                ),
            )
        ],
        transition_insertions=[
            MechanismGraphPatchTransitionInsertion(
                finding_id=finding.finding_id,
                source_finding_sha256=mechanism_omission_finding_sha256(finding),
                edge=MechanismEdgeAssessment(
                    edge_id="edge_observed_resistance_control",
                    source_stage_id="s2",
                    target_stage_id="s4",
                    relationship="Resistance preceded the contested control situation.",
                    status="observed_sequence",
                    evidence_ids=["e2", "e3"],
                    hypothesis_ids=["h1", "h2"],
                    reasoning=(
                        "The accepted source records resistance before the later "
                        "contested control situation."
                    ),
                ),
            )
        ],
    )


def _graph_patch_acceptance(trace, source_critique, patch, repair_context):
    inserted_id = patch.transition_insertions[0].edge.edge_id
    existing_incident_ids = {"edge_1", "edge_2", "edge_3"}
    constraint_judgments = []
    for constraint in repair_context.constraints:
        if constraint.target_id == "s2":
            stage_ids, edge_ids = ["s2"], []
        elif constraint.target_id == "omit_resistance_to_control":
            stage_ids, edge_ids = ["s2", "s4"], [inserted_id]
        else:
            stage_ids, edge_ids = [constraint.target_id], []
        constraint_judgments.append(
            MechanismRepairConstraintJudgment(
                constraint_id=constraint.constraint_id,
                disposition="satisfied",
                satisfied_by_stage_ids=stage_ids,
                satisfied_by_edge_ids=edge_ids,
                reasoning=(
                    "The cited patched object retains the exact observed content "
                    "and grounding required by this constraint."
                ),
            )
        )
    return MechanismGraphPatchCritique(
        patch_sha256=mechanism_graph_patch_sha256(patch),
        patched_mechanism_trace_sha256=mechanism_trace_sha256(trace),
        stage_judgments=[
            MechanismStageJudgment(
                stage_id="s2",
                disposition="accepted",
                reasoning="The revised stage contains only the supported event.",
                recommendation="Retain the revised stage description.",
            )
        ],
        inserted_edge_judgments=[
            MechanismEdgeJudgment(
                edge_id=inserted_id,
                disposition="accepted",
                recommended_status="observed_sequence",
                evidence_assessment="direct_transition",
                reasoning="The cited evidence directly records the stated sequence.",
            )
        ],
        incident_existing_edge_judgments=[
            item.model_copy(deep=True)
            for item in source_critique.edge_judgments
            if item.edge_id in existing_incident_ids
        ],
        repair_constraint_judgments=constraint_judgments,
        recommended_established_summary=trace.established_summary,
        recommended_unresolved_summary=trace.unresolved_summary,
        overall_assessment=(
            "The bounded patch resolves both material findings without changing "
            "the meaning of any retained graph object."
        ),
    )


def test_patch_changes_only_rejected_stage_descriptions() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    patch = _description_patch(trace, critique)

    result = apply_mechanism_stage_description_patch(trace, critique, patch)

    before = trace.model_dump(mode="json")
    after = result.model_dump(mode="json")
    assert [stage.stage_id for stage in result.stages] == ["s1", "s2", "s3", "s4"]
    assert result.stages[1].description != trace.stages[1].description
    assert result.stages[2].description != trace.stages[2].description
    for index in (1, 2):
        before["stages"][index]["description"] = after["stages"][index][
            "description"
        ]
    assert after == before


def test_patch_rejects_stale_base_hash() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    patch = _description_patch(trace, critique).model_copy(
        update={"base_mechanism_trace_sha256": "0" * 64}, deep=True
    )

    with pytest.raises(ValueError, match="stale for the base trace"):
        apply_mechanism_stage_description_patch(trace, critique, patch)


def test_patch_rejects_accepted_stage_target() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    patch = _description_patch(trace, critique)
    accepted_stage = trace.stages[0]
    accepted_judgment = critique.stage_judgments[0]
    patch.operations.append(
        MechanismStageDescriptionPatchOperation(
            stage_id=accepted_stage.stage_id,
            expected_stage_sha256=mechanism_stage_sha256(accepted_stage),
            source_judgment_sha256=mechanism_stage_judgment_sha256(
                accepted_judgment
            ),
            replacement_description="An unauthorized replacement description.",
        )
    )

    with pytest.raises(ValueError, match="target coverage mismatch"):
        apply_mechanism_stage_description_patch(trace, critique, patch)


def test_patch_prompt_excludes_unaffected_stage_descriptions() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    expected = _description_patch(trace, critique)

    with mock_patch(
        "pt.pass_mechanism_patch.call_llm", return_value=expected
    ) as call:
        actual = run_mechanism_stage_description_patch(
            trace,
            critique,
            _extraction(),
            _space(),
            model=None,
            trace_id="focused-patch-prompt",
            repair_context=repair_context,
        )

    prompt = call.call_args.args[0]
    assert actual == expected
    assert mechanism_trace_sha256(trace) in prompt
    assert mechanism_critique_sha256(critique) in prompt
    assert "Civilian initiation is observed." not in prompt
    assert "control implications remain unresolved" not in prompt
    assert call.call_args.kwargs["task"] == (
        "process_tracing.mechanism_stage_description_patch"
    )


def test_composed_audit_carries_only_hash_stable_prior_judgments() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    patch = _description_patch(trace, critique)
    patched = apply_mechanism_stage_description_patch(trace, critique, patch)
    focused = _focused_acceptance(patched, critique, patch, repair_context)

    combined = compose_mechanism_stage_description_patch_critique(
        critique,
        focused,
        patch=patch,
        patched_trace=patched,
        extraction=_extraction(),
        hypothesis_space=_space(),
        repair_context=repair_context,
    )

    by_stage = {item.stage_id: item for item in combined.stage_judgments}
    assert by_stage["s1"] == critique.stage_judgments[0]
    assert by_stage["s4"] == critique.stage_judgments[3]
    assert by_stage["s2"].disposition == "accepted"
    assert by_stage["s3"].disposition == "accepted"
    assert {item.constraint_id for item in combined.repair_constraint_judgments} == {
        item.constraint_id for item in repair_context.constraints
    }


def test_focused_audit_cannot_expand_patch_into_edge_or_summary_changes() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    patch = _description_patch(trace, critique)
    patched = apply_mechanism_stage_description_patch(trace, critique, patch)
    focused = _focused_acceptance(patched, critique, patch, repair_context)
    changed_edge = focused.model_copy(deep=True)
    changed_edge.incident_edge_judgments[0].replacement_reasoning = (
        "This would silently widen the patch into an edge rewrite."
    )

    with pytest.raises(ValueError, match="cannot change incident edge"):
        compose_mechanism_stage_description_patch_critique(
            critique,
            changed_edge,
            patch=patch,
            patched_trace=patched,
            extraction=_extraction(),
            hypothesis_space=_space(),
            repair_context=repair_context,
        )

    changed_summary = focused.model_copy(
        update={
            "recommended_established_summary": (
                "A different summary would silently expand the patch boundary."
            )
        },
        deep=True,
    )
    with pytest.raises(ValueError, match="cannot rewrite mechanism summaries"):
        compose_mechanism_stage_description_patch_critique(
            critique,
            changed_summary,
            patch=patch,
            patched_trace=patched,
            extraction=_extraction(),
            hypothesis_space=_space(),
            repair_context=repair_context,
        )


def test_patch_attempt_reconstructs_accepted_resolution() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    patch = _description_patch(trace, critique)
    patched = apply_mechanism_stage_description_patch(trace, critique, patch)
    focused = _focused_acceptance(patched, critique, patch, repair_context)
    combined = compose_mechanism_stage_description_patch_critique(
        critique,
        focused,
        patch=patch,
        patched_trace=patched,
        extraction=_extraction(),
        hypothesis_space=_space(),
        repair_context=repair_context,
    )
    patch_attempt = MechanismAuditAttempt(
        attempt=2,
        action="stage_description_patch_audit",
        reviewer_model="fixture-auditor",
        candidate_mechanism_trace=patched,
        candidate_mechanism_trace_sha256=mechanism_trace_sha256(patched),
        critique=combined,
        stage_description_patch=patch,
    )
    assert "stage_description_patch" not in source_attempt.model_dump(mode="json")
    assert patch_attempt.model_dump(mode="json")["stage_description_patch"] == (
        patch.model_dump(mode="json")
    )
    final, corrections = apply_mechanism_critique(
        patched,
        combined,
        _extraction(),
        _space(),
        repair_context,
    )
    resolution = MechanismAuditResolution(
        status="accepted",
        attempts=[source_attempt, patch_attempt],
        repair_constraints=repair_context.constraints,
        corrections=corrections,
        final_mechanism_trace_sha256=mechanism_trace_sha256(final),
        final_critique=combined,
    )

    assert (
        require_mechanism_audit_integrity(
            resolution,
            final,
            _extraction(),
            _space(),
        )
        is resolution
    )


def test_resolver_uses_one_patch_instead_of_available_full_dag_repair() -> None:
    trace = _trace()
    critique = _haitian_shaped_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    stage_patch = _description_patch(trace, critique)
    patched = apply_mechanism_stage_description_patch(trace, critique, stage_patch)
    focused = _focused_acceptance(patched, critique, stage_patch, repair_context)
    combined = compose_mechanism_stage_description_patch_critique(
        critique,
        focused,
        patch=stage_patch,
        patched_trace=patched,
        extraction=_extraction(),
        hypothesis_space=_space(),
        repair_context=repair_context,
    )
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )

    with (
        mock_patch("pt.mechanism_repair.run_mechanism_critic", return_value=critique),
        mock_patch(
            "pt.mechanism_repair.run_mechanism_stage_description_patch",
            return_value=stage_patch,
        ) as patch_producer,
        mock_patch(
            "pt.mechanism_repair.run_mechanism_stage_description_patch_critic",
            return_value=(focused, combined),
        ) as patch_auditor,
        mock_patch("pt.mechanism_repair.run_mechanism_trace") as full_replacement,
    ):
        final, resolution = resolve_mechanism_audit(
            trace,
            _extraction(),
            _space(),
            partition,
            testing,
            discriminator,
            analyst_model="analyst",
            audit_model="auditor",
            trace_id="haitian-shaped-fixture",
            repair_attempts=1,
            verbose=False,
        )

    assert final.stages[1].description == patched.stages[1].description
    assert final.stages[2].description == patched.stages[2].description
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_audit",
        "stage_description_patch_audit",
    ]
    patch_producer.assert_called_once()
    patch_auditor.assert_called_once()
    full_replacement.assert_not_called()


def test_graph_patch_preserves_untouched_objects_and_forbids_causal_insertion() -> None:
    trace = _trace()
    critique = _mixed_material_critique()
    patch = _graph_patch(trace, critique)

    result = apply_mechanism_graph_patch(trace, critique, patch)

    assert result.stages[1].description != trace.stages[1].description
    assert result.stages[0] == trace.stages[0]
    assert result.stages[2:] == trace.stages[2:]
    assert result.edges[:-1] == trace.edges
    assert result.edges[-1] == patch.transition_insertions[0].edge
    assert result.established_summary == trace.established_summary
    assert result.unresolved_summary == trace.unresolved_summary

    strengthened = patch.model_copy(deep=True)
    strengthened.transition_insertions[0].edge.status = "supported_causal_link"
    with pytest.raises(ValueError, match="cannot introduce a causal claim"):
        apply_mechanism_graph_patch(trace, critique, strengthened)


def test_graph_patch_prompts_keep_semantics_inside_the_typed_envelope() -> None:
    producer = " ".join(
        Path("pt/prompts/pass_mechanism_graph_patch.yaml").read_text().split()
    )
    auditor = " ".join(
        Path("pt/prompts/pass_mechanism_graph_patch_audit.yaml").read_text().split()
    )

    assert "MUST be `observed_sequence`" in producer
    assert "cannot introduce a causal claim" in producer
    assert "Return complete target coverage" in producer
    assert "Review every inserted edge exactly once" in auditor
    assert "mark its transition repair constraint `unsatisfied`" in auditor
    assert "collectively cover every exact evidence and prediction ID" in auditor
    assert "Return both summaries byte-for-byte" in auditor


def test_graph_patch_schema_rejects_control_characters_before_application() -> None:
    trace = _trace()
    critique = _mixed_material_critique()
    payload = _graph_patch(trace, critique).model_dump(mode="python")
    payload["stage_operations"][0]["replacement_description"] = "Bad\x03text"

    with pytest.raises(ValidationError, match="invalid control character"):
        MechanismGraphPatch.model_validate(payload)

    payload = _graph_patch(trace, critique).model_dump(mode="python")
    payload["transition_insertions"][0]["edge"]["reasoning"] = (
        "Invalid control\x03character text"
    )
    with pytest.raises(ValidationError, match="invalid control characters"):
        MechanismGraphPatch.model_validate(payload)


def test_graph_patch_focused_audit_resolves_exact_material_findings() -> None:
    trace = _trace()
    critique = _mixed_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    patch = _graph_patch(trace, critique)
    patched = apply_mechanism_graph_patch(trace, critique, patch)
    focused = _graph_patch_acceptance(
        patched,
        critique,
        patch,
        repair_context,
    )

    combined = compose_mechanism_graph_patch_critique(
        critique,
        focused,
        patch=patch,
        patched_trace=patched,
        extraction=_extraction(),
        hypothesis_space=_space(),
        repair_context=repair_context,
    )

    assert combined.omission_findings == []
    assert all(
        item.disposition == "accepted" for item in combined.stage_judgments
    )
    assert combined.edge_judgments[-1].edge_id == (
        patch.transition_insertions[0].edge.edge_id
    )
    assert all(
        item.disposition == "satisfied"
        for item in combined.repair_constraint_judgments
    )


def test_resolver_uses_graph_patch_for_mixed_stage_and_transition_findings() -> None:
    trace = _trace()
    critique = _mixed_material_critique()
    source_attempt = _source_attempt(trace, critique)
    repair_context = build_mechanism_repair_context([source_attempt])
    graph_patch = _graph_patch(trace, critique)
    patched = apply_mechanism_graph_patch(trace, critique, graph_patch)
    focused = _graph_patch_acceptance(
        patched,
        critique,
        graph_patch,
        repair_context,
    )
    combined = compose_mechanism_graph_patch_critique(
        critique,
        focused,
        patch=graph_patch,
        patched_trace=patched,
        extraction=_extraction(),
        hypothesis_space=_space(),
        repair_context=repair_context,
    )
    testing = _make_testing()
    partition = _make_adequate_partition()
    discriminator = _make_accepted_discriminator_resolution(
        _make_extraction(),
        _make_hypothesis_space(),
        testing,
        partition,
    )

    with (
        mock_patch("pt.mechanism_repair.run_mechanism_critic", return_value=critique),
        mock_patch(
            "pt.mechanism_repair.run_mechanism_graph_patch",
            return_value=graph_patch,
        ) as patch_producer,
        mock_patch(
            "pt.mechanism_repair.run_mechanism_graph_patch_critic",
            return_value=(focused, combined),
        ) as patch_auditor,
        mock_patch("pt.mechanism_repair.run_mechanism_trace") as full_replacement,
    ):
        final, resolution = resolve_mechanism_audit(
            trace,
            _extraction(),
            _space(),
            partition,
            testing,
            discriminator,
            analyst_model="analyst",
            audit_model="auditor",
            trace_id="mixed-finding-fixture",
            repair_attempts=1,
            verbose=False,
        )

    assert final.stages[1].description == patched.stages[1].description
    assert final.edges[-1].edge_id == "edge_observed_resistance_control"
    assert [attempt.action for attempt in resolution.attempts] == [
        "initial_audit",
        "graph_patch_audit",
    ]
    patch_producer.assert_called_once()
    patch_auditor.assert_called_once()
    full_replacement.assert_not_called()
