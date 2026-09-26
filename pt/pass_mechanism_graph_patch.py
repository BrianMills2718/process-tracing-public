"""Hash-bound repair of rejected stage prose and observed transition omissions."""

from __future__ import annotations

import json
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import create_model

from pt.llm import call_llm
from pt.pass_mechanism_audit import (
    mechanism_trace_sha256,
    normalize_mechanism_edge_dispositions,
    require_mechanism_critique_integrity,
)
from pt.pass_mechanism_patch import (
    _canonical_sha256,
    _relevant_evidence,
    _relevant_hypotheses,
    incident_edge_ids,
    mechanism_critique_sha256,
    mechanism_stage_judgment_sha256,
    mechanism_stage_sha256,
)
from pt.schemas import (
    ExtractionResult,
    HypothesisSpace,
    MechanismCritique,
    MechanismGraphPatch,
    MechanismGraphPatchCritique,
    MechanismOmissionFinding,
    MechanismRepairContext,
    MechanismTraceResult,
)
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs


def mechanism_omission_finding_sha256(finding: MechanismOmissionFinding) -> str:
    """Return the canonical identity of one exact omission finding."""

    return _canonical_sha256(finding)


def mechanism_graph_patch_sha256(patch: MechanismGraphPatch) -> str:
    """Return the canonical identity of one exact graph patch."""

    return _canonical_sha256(patch)


def graph_patch_targets(critique: MechanismCritique) -> tuple[list[str], list[str]]:
    """Return exact mixed findings eligible for bounded graph repair.

    This first path exists only for the reproduced mixed case: at least one
    rejected stage description plus one directly observed missing transition.
    Stage-only findings retain the narrower description patch route, while a
    pure structural omission retains the established full-DAG repair route.
    Stage omissions and previously unsatisfied constraints also require a
    complete replacement because this patch cannot create or reshape stages.
    """

    unsatisfied = [
        item.constraint_id
        for item in critique.repair_constraint_judgments
        if item.disposition == "unsatisfied"
    ]
    material_stage_omissions = [
        item.finding_id
        for item in critique.omission_findings
        if item.severity == "material" and item.target_type == "stage"
    ]
    invalid_transition_omissions = [
        item.finding_id
        for item in critique.omission_findings
        if item.severity == "material"
        and item.target_type == "transition"
        and (item.grounding != "directly_observed" or not item.evidence_ids)
    ]
    if unsatisfied or material_stage_omissions or invalid_transition_omissions:
        raise ValueError(
            "graph patch cannot repair structural findings: "
            f"stage_omissions={material_stage_omissions}, "
            f"invalid_transitions={invalid_transition_omissions}, "
            f"constraints={unsatisfied}"
        )
    stage_ids = [
        item.stage_id
        for item in critique.stage_judgments
        if item.disposition == "material_revision_required"
    ]
    finding_ids = [
        item.finding_id
        for item in critique.omission_findings
        if item.severity == "material" and item.target_type == "transition"
    ]
    if not stage_ids:
        raise ValueError(
            "graph patch requires a rejected stage alongside the transition omission"
        )
    if not finding_ids:
        raise ValueError("graph patch requires a directly observed transition omission")
    return stage_ids, finding_ids


def apply_mechanism_graph_patch(
    trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    patch: MechanismGraphPatch,
) -> MechanismTraceResult:
    """Apply a complete patch while preserving every non-target object exactly."""

    expected_trace_hash = mechanism_trace_sha256(trace)
    if patch.base_mechanism_trace_sha256 != expected_trace_hash:
        raise ValueError("graph patch is stale for the base trace")
    expected_critique_hash = mechanism_critique_sha256(source_critique)
    if patch.source_critique_sha256 != expected_critique_hash:
        raise ValueError("graph patch is stale for the source critique")

    target_stage_ids, target_finding_ids = graph_patch_targets(source_critique)
    actual_stage_ids = [item.stage_id for item in patch.stage_operations]
    actual_finding_ids = [item.finding_id for item in patch.transition_insertions]
    if set(actual_stage_ids) != set(target_stage_ids):
        raise ValueError(
            "graph patch stage coverage mismatch: "
            f"expected={sorted(target_stage_ids)}, actual={sorted(actual_stage_ids)}"
        )
    if set(actual_finding_ids) != set(target_finding_ids):
        raise ValueError(
            "graph patch transition coverage mismatch: "
            f"expected={sorted(target_finding_ids)}, "
            f"actual={sorted(actual_finding_ids)}"
        )

    stage_by_id = {item.stage_id: item for item in trace.stages}
    stage_judgment_by_id = {
        item.stage_id: item for item in source_critique.stage_judgments
    }
    replacements: dict[str, str] = {}
    for operation in patch.stage_operations:
        stage = stage_by_id.get(operation.stage_id)
        if stage is None:
            raise ValueError(f"graph patch references unknown stage {operation.stage_id}")
        judgment = stage_judgment_by_id[operation.stage_id]
        if operation.expected_stage_sha256 != mechanism_stage_sha256(stage):
            raise ValueError(f"graph patch has stale stage hash for {operation.stage_id}")
        if operation.source_judgment_sha256 != mechanism_stage_judgment_sha256(
            judgment
        ):
            raise ValueError(
                f"graph patch has stale source judgment for {operation.stage_id}"
            )
        replacement = operation.replacement_description.strip()
        if replacement == stage.description:
            raise ValueError(f"graph patch is a no-op for {operation.stage_id}")
        replacements[operation.stage_id] = replacement

    finding_by_id = {
        item.finding_id: item for item in source_critique.omission_findings
    }
    existing_edge_ids = {item.edge_id for item in trace.edges}
    existing_pairs = {
        (item.source_stage_id, item.target_stage_id) for item in trace.edges
    }
    inserted_edges = []
    for insertion in patch.transition_insertions:
        finding = finding_by_id[insertion.finding_id]
        edge = insertion.edge
        if insertion.source_finding_sha256 != mechanism_omission_finding_sha256(
            finding
        ):
            raise ValueError(
                f"graph patch has stale omission finding for {insertion.finding_id}"
            )
        if edge.edge_id in existing_edge_ids:
            raise ValueError(f"graph patch reuses existing edge ID {edge.edge_id}")
        if edge.source_stage_id not in stage_by_id or edge.target_stage_id not in stage_by_id:
            raise ValueError(f"graph patch edge {edge.edge_id} has an unknown endpoint")
        if (edge.source_stage_id, edge.target_stage_id) in existing_pairs:
            raise ValueError(f"graph patch edge {edge.edge_id} duplicates a transition")
        if edge.status != "observed_sequence":
            raise ValueError(
                f"graph patch edge {edge.edge_id} must remain observed_sequence; "
                "targeted repair cannot introduce a causal claim"
            )
        if set(edge.evidence_ids) != set(finding.evidence_ids):
            raise ValueError(
                f"graph patch edge {edge.edge_id} must retain exactly the omission evidence"
            )
        endpoint_hypotheses = set(stage_by_id[edge.source_stage_id].hypothesis_ids) | set(
            stage_by_id[edge.target_stage_id].hypothesis_ids
        )
        if not set(finding.hypothesis_ids).issubset(set(edge.hypothesis_ids)):
            raise ValueError(
                f"graph patch edge {edge.edge_id} drops omission hypotheses"
            )
        if not set(edge.hypothesis_ids).issubset(endpoint_hypotheses):
            raise ValueError(
                f"graph patch edge {edge.edge_id} adds hypotheses absent from its endpoints"
            )
        inserted_edges.append(edge.model_copy(deep=True))
        existing_edge_ids.add(edge.edge_id)
        existing_pairs.add((edge.source_stage_id, edge.target_stage_id))

    patched_stages = [
        stage.model_copy(update={"description": replacements[stage.stage_id]}, deep=True)
        if stage.stage_id in replacements
        else stage.model_copy(deep=True)
        for stage in trace.stages
    ]
    patched = trace.model_copy(
        update={
            "stages": patched_stages,
            "edges": [item.model_copy(deep=True) for item in trace.edges]
            + inserted_edges,
        },
        deep=True,
    )

    original = trace.model_dump(mode="json")
    result = patched.model_dump(mode="json")
    for index, stage in enumerate(trace.stages):
        if stage.stage_id in replacements:
            original["stages"][index]["description"] = result["stages"][index][
                "description"
            ]
    original["edges"].extend(
        result["edges"][len(trace.edges) :]
    )
    if original != result:
        raise ValueError("graph patch changed content outside its envelope")
    return patched


def _patch_surface_ids(
    trace: MechanismTraceResult,
    patch: MechanismGraphPatch,
) -> tuple[list[str], list[str], list[str]]:
    stage_ids = [item.stage_id for item in patch.stage_operations]
    inserted_ids = [item.edge.edge_id for item in patch.transition_insertions]
    endpoint_ids = {
        endpoint
        for item in patch.transition_insertions
        for endpoint in (item.edge.source_stage_id, item.edge.target_stage_id)
    }
    existing_incident = [
        edge_id
        for edge_id in incident_edge_ids(trace, set(stage_ids) | endpoint_ids)
        if edge_id not in inserted_ids
    ]
    return stage_ids, inserted_ids, existing_incident


def run_mechanism_graph_patch(
    trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    model: str | None,
    trace_id: str,
    repair_context: MechanismRepairContext,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
) -> MechanismGraphPatch:
    """Elicit one typed patch without exposing any whole-DAG output surface."""

    target_stage_ids, target_finding_ids = graph_patch_targets(source_critique)
    stage_by_id = {item.stage_id: item for item in trace.stages}
    judgment_by_id = {
        item.stage_id: item for item in source_critique.stage_judgments
    }
    finding_by_id = {
        item.finding_id: item for item in source_critique.omission_findings
    }
    evidence_ids = {
        evidence_id
        for stage_id in target_stage_ids
        for evidence_id in stage_by_id[stage_id].evidence_ids
    } | {
        evidence_id
        for finding_id in target_finding_ids
        for evidence_id in finding_by_id[finding_id].evidence_ids
    }
    hypothesis_ids = {
        hypothesis_id
        for stage in trace.stages
        for hypothesis_id in stage.hypothesis_ids
    }
    base_hash = mechanism_trace_sha256(trace)
    critique_hash = mechanism_critique_sha256(source_critique)
    messages = render_prompt(
        PROMPTS_DIR / "pass_mechanism_graph_patch.yaml",
        research_question=hypothesis_space.research_question,
        base_mechanism_trace_sha256=base_hash,
        source_critique_sha256=critique_hash,
        target_stages_json=json.dumps(
            [
                {
                    "stage": stage_by_id[stage_id].model_dump(mode="json"),
                    "expected_stage_sha256": mechanism_stage_sha256(
                        stage_by_id[stage_id]
                    ),
                    "source_judgment": judgment_by_id[stage_id].model_dump(mode="json"),
                    "source_judgment_sha256": mechanism_stage_judgment_sha256(
                        judgment_by_id[stage_id]
                    ),
                }
                for stage_id in target_stage_ids
            ],
            indent=2,
        ),
        transition_findings_json=json.dumps(
            [
                {
                    "finding": finding_by_id[finding_id].model_dump(mode="json"),
                    "source_finding_sha256": mechanism_omission_finding_sha256(
                        finding_by_id[finding_id]
                    ),
                }
                for finding_id in target_finding_ids
            ],
            indent=2,
        ),
        stage_topology_json=json.dumps(
            [item.model_dump(mode="json") for item in trace.stages], indent=2
        ),
        existing_edges_json=json.dumps(
            [item.model_dump(mode="json") for item in trace.edges], indent=2
        ),
        evidence_json=json.dumps(
            _relevant_evidence(extraction, evidence_ids=evidence_ids), indent=2
        ),
        hypotheses_json=json.dumps(
            _relevant_hypotheses(
                hypothesis_space,
                hypothesis_ids=hypothesis_ids,
            ),
            indent=2,
        ),
        repair_context_json=repair_context.model_dump_json(indent=2),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )
    response_model = create_model(
        "MechanismGraphPatchResponse",
        __base__=MechanismGraphPatch,
        base_mechanism_trace_sha256=(Literal[base_hash], ...),
        source_critique_sha256=(Literal[critique_hash], ...),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if isinstance(num_retries, bool) or num_retries < 0:
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    raw = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.mechanism_graph_patch",
        trace_id=trace_id,
        **kwargs,
    )
    patch = MechanismGraphPatch.model_validate(raw.model_dump())
    apply_mechanism_graph_patch(trace, source_critique, patch)
    return patch


def require_mechanism_graph_patch_critique_integrity(
    focused: MechanismGraphPatchCritique,
    *,
    patch: MechanismGraphPatch,
    patched_trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    repair_context: MechanismRepairContext,
) -> MechanismGraphPatchCritique:
    """Require complete focused coverage and reject expansion of the patch."""

    if focused.patch_sha256 != mechanism_graph_patch_sha256(patch):
        raise ValueError("graph patch critique has a stale patch hash")
    if focused.patched_mechanism_trace_sha256 != mechanism_trace_sha256(patched_trace):
        raise ValueError("graph patch critique has a stale trace hash")
    stage_ids, inserted_ids, existing_incident_ids = _patch_surface_ids(
        patched_trace, patch
    )
    actual_stage_ids = [item.stage_id for item in focused.stage_judgments]
    actual_inserted_ids = [item.edge_id for item in focused.inserted_edge_judgments]
    actual_existing_ids = [
        item.edge_id for item in focused.incident_existing_edge_judgments
    ]
    for label, expected, actual in (
        ("stage", stage_ids, actual_stage_ids),
        ("inserted edge", inserted_ids, actual_inserted_ids),
        ("existing incident edge", existing_incident_ids, actual_existing_ids),
    ):
        if set(actual) != set(expected) or len(actual) != len(set(actual)):
            raise ValueError(
                f"graph patch critique {label} coverage mismatch: "
                f"expected={sorted(expected)}, actual={sorted(actual)}"
            )
    edge_by_id = {item.edge_id: item for item in patched_trace.edges}
    for judgment in (
        focused.inserted_edge_judgments
        + focused.incident_existing_edge_judgments
    ):
        edge = edge_by_id[judgment.edge_id]
        if (
            judgment.recommended_status != edge.status
            or judgment.replacement_reasoning is not None
        ):
            raise ValueError(
                f"graph patch audit cannot rewrite or weaken edge {edge.edge_id}"
            )
    if (
        focused.recommended_established_summary
        != patched_trace.established_summary
        or focused.recommended_unresolved_summary
        != patched_trace.unresolved_summary
    ):
        raise ValueError("graph patch audit cannot rewrite mechanism summaries")
    actual_constraint_ids = [
        item.constraint_id for item in focused.repair_constraint_judgments
    ]
    expected_constraint_ids = [item.constraint_id for item in repair_context.constraints]
    if set(actual_constraint_ids) != set(expected_constraint_ids) or len(
        actual_constraint_ids
    ) != len(set(actual_constraint_ids)):
        raise ValueError(
            "graph patch critique constraint coverage mismatch: "
            f"expected={sorted(expected_constraint_ids)}, "
            f"actual={sorted(actual_constraint_ids)}"
        )
    constraint_by_target = {
        item.target_id: item for item in repair_context.constraints
        if item.constraint_type == "resolve_material_finding"
    }
    judgment_by_constraint = {
        item.constraint_id: item for item in focused.repair_constraint_judgments
    }
    for operation in patch.stage_operations:
        constraint = constraint_by_target[operation.stage_id]
        stage_constraint_judgment = judgment_by_constraint[constraint.constraint_id]
        if stage_constraint_judgment.disposition == "satisfied" and operation.stage_id not in (
            stage_constraint_judgment.satisfied_by_stage_ids
        ):
            raise ValueError(
                f"graph patch stage constraint {constraint.constraint_id} must cite "
                f"the patched stage {operation.stage_id}"
            )
    for insertion in patch.transition_insertions:
        constraint = constraint_by_target[insertion.finding_id]
        transition_constraint_judgment = judgment_by_constraint[
            constraint.constraint_id
        ]
        if transition_constraint_judgment.disposition == "satisfied" and insertion.edge.edge_id not in (
            transition_constraint_judgment.satisfied_by_edge_ids
        ):
            raise ValueError(
                f"graph patch transition constraint {constraint.constraint_id} "
                f"must cite inserted edge {insertion.edge.edge_id}"
            )
    return focused


def compose_mechanism_graph_patch_critique(
    source_critique: MechanismCritique,
    focused: MechanismGraphPatchCritique,
    *,
    patch: MechanismGraphPatch,
    patched_trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    repair_context: MechanismRepairContext,
) -> MechanismCritique:
    """Compose a full critique from fresh patch judgments and stable prior ones."""

    require_mechanism_graph_patch_critique_integrity(
        focused,
        patch=patch,
        patched_trace=patched_trace,
        source_critique=source_critique,
        repair_context=repair_context,
    )
    fresh_stages = {item.stage_id: item for item in focused.stage_judgments}
    fresh_inserted_edges = {
        item.edge_id: item for item in focused.inserted_edge_judgments
    }
    constraint_by_target = {
        item.target_id: item
        for item in repair_context.constraints
        if item.constraint_type == "resolve_material_finding"
    }
    constraint_judgment_by_id = {
        item.constraint_id: item for item in focused.repair_constraint_judgments
    }
    retained_omissions = []
    for finding in source_critique.omission_findings:
        if finding.severity != "material":
            retained_omissions.append(finding.model_copy(deep=True))
            continue
        constraint = constraint_by_target.get(finding.finding_id)
        if constraint is None or constraint_judgment_by_id[
            constraint.constraint_id
        ].disposition != "satisfied":
            retained_omissions.append(finding.model_copy(deep=True))

    combined = MechanismCritique(
        mechanism_trace_sha256=mechanism_trace_sha256(patched_trace),
        stage_judgments=[
            fresh_stages.get(item.stage_id, item.model_copy(deep=True))
            for item in source_critique.stage_judgments
        ],
        edge_judgments=[
            item.model_copy(deep=True) for item in source_critique.edge_judgments
        ]
        + [fresh_inserted_edges[item.edge.edge_id] for item in patch.transition_insertions],
        omission_findings=retained_omissions,
        repair_constraint_judgments=[
            item.model_copy(deep=True)
            for item in focused.repair_constraint_judgments
        ],
        recommended_established_summary=focused.recommended_established_summary,
        recommended_unresolved_summary=focused.recommended_unresolved_summary,
        overall_assessment=focused.overall_assessment,
    )
    combined = normalize_mechanism_edge_dispositions(combined, patched_trace)
    return require_mechanism_critique_integrity(
        combined,
        patched_trace,
        extraction,
        hypothesis_space,
        repair_context,
    )


def run_mechanism_graph_patch_critic(
    patched_trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    patch: MechanismGraphPatch,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    model: str | None,
    trace_id: str,
    repair_context: MechanismRepairContext,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
) -> tuple[MechanismGraphPatchCritique, MechanismCritique]:
    """Re-audit only patched stages, inserted transitions, and affected seams."""

    stage_ids, inserted_ids, existing_incident_ids = _patch_surface_ids(
        patched_trace, patch
    )
    stage_by_id = {item.stage_id: item for item in patched_trace.stages}
    edge_by_id = {item.edge_id: item for item in patched_trace.edges}
    target_stages = [stage_by_id[item_id] for item_id in stage_ids]
    inserted_edges = [edge_by_id[item_id] for item_id in inserted_ids]
    existing_incident_edges = [
        edge_by_id[item_id] for item_id in existing_incident_ids
    ]
    evidence_ids = {
        evidence_id
        for stage in target_stages
        for evidence_id in stage.evidence_ids
    } | {
        evidence_id
        for edge in inserted_edges + existing_incident_edges
        for evidence_id in edge.evidence_ids
    } | {
        evidence_id
        for constraint in repair_context.constraints
        for evidence_id in constraint.evidence_ids
    }
    hypothesis_ids = {
        hypothesis_id
        for stage in patched_trace.stages
        for hypothesis_id in stage.hypothesis_ids
    }
    patch_hash = mechanism_graph_patch_sha256(patch)
    patched_hash = mechanism_trace_sha256(patched_trace)
    messages = render_prompt(
        PROMPTS_DIR / "pass_mechanism_graph_patch_audit.yaml",
        research_question=hypothesis_space.research_question,
        patch_sha256=patch_hash,
        patched_mechanism_trace_sha256=patched_hash,
        patch_json=patch.model_dump_json(indent=2),
        target_stages_json=json.dumps(
            [item.model_dump(mode="json") for item in target_stages], indent=2
        ),
        source_material_stage_judgments_json=json.dumps(
            [
                item.model_dump(mode="json")
                for item in source_critique.stage_judgments
                if item.stage_id in stage_ids
            ],
            indent=2,
        ),
        inserted_edges_json=json.dumps(
            [item.model_dump(mode="json") for item in inserted_edges], indent=2
        ),
        source_transition_findings_json=json.dumps(
            [
                item.model_dump(mode="json")
                for item in source_critique.omission_findings
                if item.finding_id
                in {insertion.finding_id for insertion in patch.transition_insertions}
            ],
            indent=2,
        ),
        incident_existing_edges_json=json.dumps(
            [item.model_dump(mode="json") for item in existing_incident_edges],
            indent=2,
        ),
        repair_context_json=repair_context.model_dump_json(indent=2),
        summaries_json=json.dumps(
            {
                "established_summary": patched_trace.established_summary,
                "unresolved_summary": patched_trace.unresolved_summary,
            },
            indent=2,
        ),
        evidence_json=json.dumps(
            _relevant_evidence(extraction, evidence_ids=evidence_ids), indent=2
        ),
        hypotheses_json=json.dumps(
            _relevant_hypotheses(
                hypothesis_space,
                hypothesis_ids=hypothesis_ids,
            ),
            indent=2,
        ),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )
    response_model = create_model(
        "MechanismGraphPatchCritiqueResponse",
        __base__=MechanismGraphPatchCritique,
        patch_sha256=(Literal[patch_hash], ...),
        patched_mechanism_trace_sha256=(Literal[patched_hash], ...),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if isinstance(num_retries, bool) or num_retries < 0:
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    raw = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.mechanism_graph_patch_audit",
        trace_id=trace_id,
        **kwargs,
    )
    focused = MechanismGraphPatchCritique.model_validate(raw.model_dump())
    combined = compose_mechanism_graph_patch_critique(
        source_critique,
        focused,
        patch=patch,
        patched_trace=patched_trace,
        extraction=extraction,
        hypothesis_space=hypothesis_space,
        repair_context=repair_context,
    )
    return focused, combined
