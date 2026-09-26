"""Hash-bound, description-only repair of rejected mechanism stages."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import BaseModel, create_model

from pt.llm import call_llm
from pt.pass_mechanism_audit import (
    mechanism_trace_sha256,
    normalize_mechanism_edge_dispositions,
    require_mechanism_critique_integrity,
)
from pt.schemas import (
    ExtractionResult,
    HypothesisSpace,
    MechanismCritique,
    MechanismEdgeJudgment,
    MechanismRepairConstraint,
    MechanismRepairContext,
    MechanismRepairConstraintJudgment,
    MechanismStage,
    MechanismStageDescriptionPatch,
    MechanismStageDescriptionPatchCritique,
    MechanismStageJudgment,
    MechanismTraceResult,
)
from pt.pass_common import PROMPTS_DIR, optional_model_kwargs


def _canonical_sha256(value: BaseModel | dict[str, Any]) -> str:
    payload = value.model_dump(mode="json") if isinstance(value, BaseModel) else value
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def mechanism_stage_sha256(stage: MechanismStage) -> str:
    """Return the canonical identity of one exact mechanism stage."""

    return _canonical_sha256(stage)


def mechanism_critique_sha256(critique: MechanismCritique) -> str:
    """Return the canonical identity of one complete mechanism critique."""

    return _canonical_sha256(critique)


def mechanism_stage_judgment_sha256(judgment: MechanismStageJudgment) -> str:
    """Return the canonical identity of one exact stage judgment."""

    return _canonical_sha256(judgment)


def mechanism_stage_description_patch_sha256(
    patch: MechanismStageDescriptionPatch,
) -> str:
    """Return the canonical identity of one exact stage-description patch."""

    return _canonical_sha256(patch)


def stage_description_patch_target_ids(critique: MechanismCritique) -> list[str]:
    """Return the exact rejected stages eligible for description-only repair.

    The prototype intentionally refuses material omissions and unsatisfied
    cumulative constraints. Those require a structural design rather than an
    implicit widening of this patch boundary.
    """

    material_omissions = [
        item.finding_id
        for item in critique.omission_findings
        if item.severity == "material"
    ]
    unsatisfied_constraints = [
        item.constraint_id
        for item in critique.repair_constraint_judgments
        if item.disposition == "unsatisfied"
    ]
    if material_omissions or unsatisfied_constraints:
        raise ValueError(
            "stage-description patch cannot repair structural findings: "
            f"omissions={material_omissions}, "
            f"constraints={unsatisfied_constraints}"
        )
    target_ids = [
        item.stage_id
        for item in critique.stage_judgments
        if item.disposition == "material_revision_required"
    ]
    if not target_ids:
        raise ValueError("stage-description patch requires a rejected stage")
    return target_ids


def incident_edge_ids(
    trace: MechanismTraceResult,
    target_stage_ids: list[str] | set[str],
) -> list[str]:
    """Return edges whose interpretation can change with a patched endpoint."""

    targets = set(target_stage_ids)
    return [
        edge.edge_id
        for edge in trace.edges
        if edge.source_stage_id in targets or edge.target_stage_id in targets
    ]


def affected_constraint_ids(
    critique: MechanismCritique,
    *,
    repair_context: MechanismRepairContext,
    target_stage_ids: list[str] | set[str],
    target_edge_ids: list[str] | set[str],
) -> list[str]:
    """Return prior constraint judgments whose cited objects enter the patch."""

    stage_ids = set(target_stage_ids)
    edge_ids = set(target_edge_ids)
    prior_by_id = {
        judgment.constraint_id: judgment
        for judgment in critique.repair_constraint_judgments
    }
    affected: list[str] = []
    for constraint in repair_context.constraints:
        prior = prior_by_id.get(constraint.constraint_id)
        if prior is not None and (
            stage_ids.intersection(prior.satisfied_by_stage_ids)
            or edge_ids.intersection(prior.satisfied_by_edge_ids)
        ):
            affected.append(constraint.constraint_id)
            continue
        if (
            prior is None
            and constraint.target_kind == "stage"
            and constraint.target_id in stage_ids
            and constraint.constraint_type != "preserve_accepted_stage"
        ):
            affected.append(constraint.constraint_id)
    return affected


def apply_mechanism_stage_description_patch(
    trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    patch: MechanismStageDescriptionPatch,
) -> MechanismTraceResult:
    """Apply only complete, hash-current replacements of rejected descriptions."""

    expected_trace_hash = mechanism_trace_sha256(trace)
    if patch.base_mechanism_trace_sha256 != expected_trace_hash:
        raise ValueError(
            "stage-description patch is stale for the base trace "
            f"(patch={patch.base_mechanism_trace_sha256}, "
            f"candidate={expected_trace_hash})"
        )
    expected_critique_hash = mechanism_critique_sha256(source_critique)
    if patch.source_critique_sha256 != expected_critique_hash:
        raise ValueError(
            "stage-description patch is stale for the source critique "
            f"(patch={patch.source_critique_sha256}, "
            f"critique={expected_critique_hash})"
        )
    target_ids = stage_description_patch_target_ids(source_critique)
    operation_ids = [operation.stage_id for operation in patch.operations]
    if set(operation_ids) != set(target_ids):
        raise ValueError(
            "stage-description patch target coverage mismatch: "
            f"expected={sorted(target_ids)}, actual={sorted(operation_ids)}"
        )

    stages_by_id = {stage.stage_id: stage for stage in trace.stages}
    judgments_by_id = {
        judgment.stage_id: judgment for judgment in source_critique.stage_judgments
    }
    replacements: dict[str, str] = {}
    for operation in patch.operations:
        stage = stages_by_id.get(operation.stage_id)
        if stage is None:
            raise ValueError(
                f"stage-description patch references unknown stage {operation.stage_id}"
            )
        judgment = judgments_by_id[operation.stage_id]
        expected_stage_hash = mechanism_stage_sha256(stage)
        if operation.expected_stage_sha256 != expected_stage_hash:
            raise ValueError(
                f"stage-description patch has stale stage hash for {operation.stage_id}"
            )
        expected_judgment_hash = mechanism_stage_judgment_sha256(judgment)
        if operation.source_judgment_sha256 != expected_judgment_hash:
            raise ValueError(
                "stage-description patch has stale source judgment for "
                f"{operation.stage_id}"
            )
        replacement = operation.replacement_description.strip()
        if replacement == stage.description:
            raise ValueError(
                f"stage-description patch is a no-op for {operation.stage_id}"
            )
        replacements[operation.stage_id] = replacement

    patched_stages = [
        stage.model_copy(
            update={"description": replacements[stage.stage_id]},
            deep=True,
        )
        if stage.stage_id in replacements
        else stage.model_copy(deep=True)
        for stage in trace.stages
    ]
    patched = trace.model_copy(update={"stages": patched_stages}, deep=True)

    original = trace.model_dump(mode="json")
    result = patched.model_dump(mode="json")
    for index, stage in enumerate(trace.stages):
        if stage.stage_id in replacements:
            original["stages"][index]["description"] = result["stages"][index][
                "description"
            ]
    if original != result:
        raise ValueError("stage-description patch changed content outside its envelope")
    return patched


def _relevant_evidence(
    extraction: ExtractionResult,
    *,
    evidence_ids: set[str],
) -> list[dict[str, Any]]:
    by_id = {item.id: item for item in extraction.evidence}
    missing = evidence_ids - set(by_id)
    if missing:
        raise ValueError(
            f"stage-description patch references unknown evidence: {sorted(missing)}"
        )
    return [
        {
            "id": by_id[item_id].id,
            "description": by_id[item_id].description,
            "source_quote": (
                by_id[item_id].source_quote or by_id[item_id].source_text[:500]
            ),
            "source_id": by_id[item_id].source_id,
            "source_group": by_id[item_id].source_group,
            "source_genre": by_id[item_id].source_genre,
            "approximate_date": by_id[item_id].approximate_date,
        }
        for item_id in sorted(evidence_ids)
    ]


def _relevant_hypotheses(
    hypothesis_space: HypothesisSpace,
    *,
    hypothesis_ids: set[str],
) -> list[dict[str, Any]]:
    by_id = {item.id: item for item in hypothesis_space.hypotheses}
    missing = hypothesis_ids - set(by_id)
    if missing:
        raise ValueError(
            f"stage-description patch references unknown hypotheses: {sorted(missing)}"
        )
    return [
        {
            "id": by_id[item_id].id,
            "description": by_id[item_id].description,
            "causal_mechanism": by_id[item_id].causal_mechanism,
            "observable_predictions": [
                prediction.model_dump(mode="json")
                for prediction in by_id[item_id].observable_predictions
            ],
        }
        for item_id in sorted(hypothesis_ids)
    ]


def _affected_constraints(
    repair_context: MechanismRepairContext,
    constraint_ids: list[str],
) -> list[MechanismRepairConstraint]:
    by_id = {item.constraint_id: item for item in repair_context.constraints}
    missing = set(constraint_ids) - set(by_id)
    if missing:
        raise ValueError(
            f"stage-description patch references unknown constraints: {sorted(missing)}"
        )
    return [by_id[item_id] for item_id in constraint_ids]


def run_mechanism_stage_description_patch(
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
) -> MechanismStageDescriptionPatch:
    """Elicit one integrated patch without exposing the full DAG to rewriting."""

    target_ids = stage_description_patch_target_ids(source_critique)
    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    judgment_by_id = {
        judgment.stage_id: judgment for judgment in source_critique.stage_judgments
    }
    targets = [stage_by_id[stage_id] for stage_id in target_ids]
    judgments = [judgment_by_id[stage_id] for stage_id in target_ids]
    edges = [
        edge
        for edge in trace.edges
        if edge.edge_id in incident_edge_ids(trace, target_ids)
    ]
    evidence_ids = {
        evidence_id
        for stage in targets
        for evidence_id in stage.evidence_ids
    } | {
        evidence_id
        for judgment in judgments
        for evidence_id in judgment.evidence_ids
    }
    hypothesis_ids = {
        hypothesis_id
        for stage in targets
        for hypothesis_id in stage.hypothesis_ids
    } | {
        hypothesis_id
        for edge in edges
        for hypothesis_id in edge.hypothesis_ids
    }
    base_hash = mechanism_trace_sha256(trace)
    critique_hash = mechanism_critique_sha256(source_critique)
    edge_ids = [edge.edge_id for edge in edges]
    constraint_ids = affected_constraint_ids(
        source_critique,
        repair_context=repair_context,
        target_stage_ids=target_ids,
        target_edge_ids=edge_ids,
    )
    focused_repair_context = MechanismRepairContext(
        constraints=_affected_constraints(repair_context, constraint_ids)
    )
    messages = render_prompt(
        PROMPTS_DIR / "pass_mechanism_patch.yaml",
        research_question=hypothesis_space.research_question,
        base_mechanism_trace_sha256=base_hash,
        source_critique_sha256=critique_hash,
        target_stages_json=json.dumps(
            [
                {
                    "stage": stage.model_dump(mode="json"),
                    "expected_stage_sha256": mechanism_stage_sha256(stage),
                    "source_judgment_sha256": mechanism_stage_judgment_sha256(
                        judgment_by_id[stage.stage_id]
                    ),
                }
                for stage in targets
            ],
            indent=2,
        ),
        material_judgments_json=json.dumps(
            [judgment.model_dump(mode="json") for judgment in judgments], indent=2
        ),
        incident_edges_json=json.dumps(
            [edge.model_dump(mode="json") for edge in edges], indent=2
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
        repair_context_json=focused_repair_context.model_dump_json(indent=2),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )
    response_model = create_model(
        "MechanismStageDescriptionPatchResponse",
        __base__=MechanismStageDescriptionPatch,
        base_mechanism_trace_sha256=(Literal[base_hash], ...),
        source_critique_sha256=(Literal[critique_hash], ...),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if (
            isinstance(num_retries, bool)
            or not isinstance(num_retries, int)
            or num_retries < 0
        ):
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    raw = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.mechanism_stage_description_patch",
        trace_id=trace_id,
        **kwargs,
    )
    patch = MechanismStageDescriptionPatch.model_validate(raw.model_dump())
    apply_mechanism_stage_description_patch(trace, source_critique, patch)
    return patch


def require_mechanism_stage_description_patch_critique_integrity(
    focused: MechanismStageDescriptionPatchCritique,
    *,
    patch: MechanismStageDescriptionPatch,
    patched_trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    repair_context: MechanismRepairContext,
) -> MechanismStageDescriptionPatchCritique:
    """Require exact focused coverage of every object the patch can affect."""

    patch_hash = mechanism_stage_description_patch_sha256(patch)
    if focused.patch_sha256 != patch_hash:
        raise ValueError("stage-description patch critique has a stale patch hash")
    patched_hash = mechanism_trace_sha256(patched_trace)
    if focused.patched_mechanism_trace_sha256 != patched_hash:
        raise ValueError("stage-description patch critique has a stale trace hash")
    target_ids = stage_description_patch_target_ids(source_critique)
    actual_stage_ids = [item.stage_id for item in focused.stage_judgments]
    if set(actual_stage_ids) != set(target_ids) or len(actual_stage_ids) != len(
        set(actual_stage_ids)
    ):
        raise ValueError(
            "stage-description patch critique target coverage mismatch: "
            f"expected={sorted(target_ids)}, actual={sorted(actual_stage_ids)}"
        )
    expected_edge_ids = incident_edge_ids(patched_trace, target_ids)
    actual_edge_ids = [item.edge_id for item in focused.incident_edge_judgments]
    if set(actual_edge_ids) != set(expected_edge_ids) or len(actual_edge_ids) != len(
        set(actual_edge_ids)
    ):
        raise ValueError(
            "stage-description patch critique edge coverage mismatch: "
            f"expected={sorted(expected_edge_ids)}, actual={sorted(actual_edge_ids)}"
        )
    edge_by_id = {edge.edge_id: edge for edge in patched_trace.edges}
    for judgment in focused.incident_edge_judgments:
        edge = edge_by_id[judgment.edge_id]
        if (
            judgment.recommended_status != edge.status
            or judgment.replacement_reasoning is not None
        ):
            raise ValueError(
                "stage-description patch audit cannot change incident edge "
                f"{edge.edge_id}; the repair exceeds its containment envelope"
            )
    if (
        focused.recommended_established_summary
        != patched_trace.established_summary
        or focused.recommended_unresolved_summary
        != patched_trace.unresolved_summary
    ):
        raise ValueError(
            "stage-description patch audit cannot rewrite mechanism summaries"
        )
    expected_constraint_ids = affected_constraint_ids(
        source_critique,
        repair_context=repair_context,
        target_stage_ids=target_ids,
        target_edge_ids=expected_edge_ids,
    )
    actual_constraint_ids = [
        item.constraint_id for item in focused.repair_constraint_judgments
    ]
    if set(actual_constraint_ids) != set(expected_constraint_ids) or len(
        actual_constraint_ids
    ) != len(set(actual_constraint_ids)):
        raise ValueError(
            "stage-description patch critique constraint coverage mismatch: "
            f"expected={sorted(expected_constraint_ids)}, "
            f"actual={sorted(actual_constraint_ids)}"
        )
    return focused


def compose_mechanism_stage_description_patch_critique(
    source_critique: MechanismCritique,
    focused: MechanismStageDescriptionPatchCritique,
    *,
    patch: MechanismStageDescriptionPatch,
    patched_trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    repair_context: MechanismRepairContext,
) -> MechanismCritique:
    """Combine fresh affected-object judgments with hash-stable prior judgments."""

    require_mechanism_stage_description_patch_critique_integrity(
        focused,
        patch=patch,
        patched_trace=patched_trace,
        source_critique=source_critique,
        repair_context=repair_context,
    )
    fresh_stages = {item.stage_id: item for item in focused.stage_judgments}
    fresh_edges = {item.edge_id: item for item in focused.incident_edge_judgments}
    fresh_constraints = {
        item.constraint_id: item for item in focused.repair_constraint_judgments
    }
    source_constraints = {
        item.constraint_id: item
        for item in source_critique.repair_constraint_judgments
    }
    source_stage_judgments = {
        item.stage_id: item for item in source_critique.stage_judgments
    }
    patch_target_ids = {operation.stage_id for operation in patch.operations}
    stage_by_id = {stage.stage_id: stage for stage in patched_trace.stages}
    combined_constraint_judgments: list[MechanismRepairConstraintJudgment] = []
    for constraint in repair_context.constraints:
        if constraint.constraint_id in fresh_constraints:
            combined_constraint_judgments.append(
                fresh_constraints[constraint.constraint_id]
            )
            continue
        if constraint.constraint_id in source_constraints:
            combined_constraint_judgments.append(
                source_constraints[constraint.constraint_id].model_copy(deep=True)
            )
            continue
        stage = stage_by_id.get(constraint.target_id)
        source_stage_judgment = source_stage_judgments.get(constraint.target_id)
        if (
            constraint.constraint_type != "preserve_accepted_stage"
            or stage is None
            or constraint.target_id in patch_target_ids
            or source_stage_judgment is None
            or source_stage_judgment.disposition != "accepted"
        ):
            raise ValueError(
                "stage-description patch cannot carry an unreviewed constraint: "
                f"{constraint.constraint_id}"
            )
        combined_constraint_judgments.append(
            MechanismRepairConstraintJudgment(
                constraint_id=constraint.constraint_id,
                disposition="satisfied",
                satisfied_by_stage_ids=[stage.stage_id],
                satisfied_by_edge_ids=[],
                reasoning=(
                    "The exact accepted stage object is hash-identical to the "
                    "source audit candidate and retains the required grounding."
                ),
            )
        )

    combined = MechanismCritique(
        mechanism_trace_sha256=mechanism_trace_sha256(patched_trace),
        stage_judgments=[
            fresh_stages.get(item.stage_id, item.model_copy(deep=True))
            for item in source_critique.stage_judgments
        ],
        edge_judgments=[
            fresh_edges.get(item.edge_id, item.model_copy(deep=True))
            for item in source_critique.edge_judgments
        ],
        omission_findings=[
            item.model_copy(deep=True) for item in source_critique.omission_findings
        ],
        repair_constraint_judgments=combined_constraint_judgments,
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


def run_mechanism_stage_description_patch_critic(
    patched_trace: MechanismTraceResult,
    source_critique: MechanismCritique,
    patch: MechanismStageDescriptionPatch,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    *,
    model: str | None,
    trace_id: str,
    repair_context: MechanismRepairContext,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
) -> tuple[MechanismStageDescriptionPatchCritique, MechanismCritique]:
    """Audit only patched stages, incident edges, affected constraints, and summaries."""

    target_ids = stage_description_patch_target_ids(source_critique)
    stage_by_id = {stage.stage_id: stage for stage in patched_trace.stages}
    target_stages = [stage_by_id[stage_id] for stage_id in target_ids]
    edge_ids = incident_edge_ids(patched_trace, target_ids)
    edge_by_id = {edge.edge_id: edge for edge in patched_trace.edges}
    edges = [edge_by_id[edge_id] for edge_id in edge_ids]
    constraint_ids = affected_constraint_ids(
        source_critique,
        repair_context=repair_context,
        target_stage_ids=target_ids,
        target_edge_ids=edge_ids,
    )
    constraints = _affected_constraints(repair_context, constraint_ids)
    evidence_ids = {
        evidence_id
        for stage in target_stages
        for evidence_id in stage.evidence_ids
    } | {
        evidence_id for edge in edges for evidence_id in edge.evidence_ids
    } | {
        evidence_id
        for constraint in constraints
        for evidence_id in constraint.evidence_ids
    }
    hypothesis_ids = {
        hypothesis_id
        for stage in target_stages
        for hypothesis_id in stage.hypothesis_ids
    } | {
        hypothesis_id
        for edge in edges
        for hypothesis_id in edge.hypothesis_ids
    }
    source_material_judgments = [
        judgment
        for judgment in source_critique.stage_judgments
        if judgment.stage_id in target_ids
    ]
    prior_constraint_judgment_by_id = {
        item.constraint_id: item
        for item in source_critique.repair_constraint_judgments
    }
    patch_hash = mechanism_stage_description_patch_sha256(patch)
    patched_hash = mechanism_trace_sha256(patched_trace)
    messages = render_prompt(
        PROMPTS_DIR / "pass_mechanism_patch_audit.yaml",
        research_question=hypothesis_space.research_question,
        patch_sha256=patch_hash,
        patched_mechanism_trace_sha256=patched_hash,
        patch_json=patch.model_dump_json(indent=2),
        target_stages_json=json.dumps(
            [stage.model_dump(mode="json") for stage in target_stages], indent=2
        ),
        source_material_judgments_json=json.dumps(
            [item.model_dump(mode="json") for item in source_material_judgments],
            indent=2,
        ),
        incident_edges_json=json.dumps(
            [edge.model_dump(mode="json") for edge in edges], indent=2
        ),
        summaries_json=json.dumps(
            {
                "established_summary": patched_trace.established_summary,
                "unresolved_summary": patched_trace.unresolved_summary,
            },
            indent=2,
        ),
        affected_constraints_json=json.dumps(
            [
                {
                    "constraint": constraint.model_dump(mode="json"),
                    "prior_judgment": (
                        prior_constraint_judgment_by_id[
                            constraint.constraint_id
                        ].model_dump(mode="json")
                        if constraint.constraint_id
                        in prior_constraint_judgment_by_id
                        else None
                    ),
                }
                for constraint in constraints
            ],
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
        "MechanismStageDescriptionPatchCritiqueResponse",
        __base__=MechanismStageDescriptionPatchCritique,
        patch_sha256=(Literal[patch_hash], ...),
        patched_mechanism_trace_sha256=(Literal[patched_hash], ...),
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if (
            isinstance(num_retries, bool)
            or not isinstance(num_retries, int)
            or num_retries < 0
        ):
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    raw = call_llm(
        messages[0]["content"],
        response_model,
        task="process_tracing.mechanism_stage_description_patch_audit",
        trace_id=trace_id,
        **kwargs,
    )
    focused = MechanismStageDescriptionPatchCritique.model_validate(raw.model_dump())
    combined = compose_mechanism_stage_description_patch_critique(
        source_critique,
        focused,
        patch=patch,
        patched_trace=patched_trace,
        extraction=extraction,
        hypothesis_space=hypothesis_space,
        repair_context=repair_context,
    )
    return focused, combined
