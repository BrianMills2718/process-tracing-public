"""Independent semantic audit and conservative correction of mechanism DAGs."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Literal, Sequence
from uuid import uuid4

from llm_client import render_prompt
from pydantic import create_model

from pt.llm import call_llm
from pt.pass_discriminator_audit import require_discriminator_audit_integrity
from pt.schemas import (
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismAcceptedDiscriminatorContext,
    MechanismAuditAttempt,
    MechanismAuditCorrection,
    MechanismAuditResolution,
    MechanismCritique,
    MechanismDiscriminatorAttemptSummary,
    MechanismDiscriminatorContext,
    MechanismEdgeProseAudit,
    MechanismEdgeStatus,
    MechanismPredictionContrastRef,
    MechanismRejectedDiscriminatorContext,
    MechanismRepairConstraint,
    MechanismRepairContext,
    MechanismDefectVerification,
    MechanismProtectedStageVerification,
    MechanismRepairVerification,
    MechanismTraceResult,
    PartitionAudit,
    TestingResult,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs

MECHANISM_AUDIT_CONTEXT_MAX_CHARS = 3_000_000
MAX_VALIDATION_REPAIRS = int(
    os.getenv("PT_MECHANISM_AUDIT_VALIDATION_REPAIRS", "2")
)

_ALLOWED_FINAL_STATUSES: dict[MechanismEdgeStatus, set[MechanismEdgeStatus]] = {
    "supported_causal_link": {
        "supported_causal_link",
        "contested_causal_link",
        "observed_sequence",
        "unresolved_link",
    },
    "contested_causal_link": {
        "contested_causal_link",
        "observed_sequence",
        "unresolved_link",
    },
    "observed_sequence": {"observed_sequence", "unresolved_link"},
    "unresolved_link": {"unresolved_link"},
}


class MechanismAuditBlockedError(ValueError):
    """Raised when material semantic omissions remain after bounded repair."""


def mechanism_trace_sha256(trace: MechanismTraceResult) -> str:
    """Return a canonical hash for one exact mechanism artifact."""

    payload = json.dumps(
        trace.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def discriminator_resolution_sha256(
    resolution: DiscriminatorAuditResolution,
) -> str:
    """Return the canonical hash of the complete discriminator lineage."""

    payload = json.dumps(
        resolution.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_mechanism_discriminator_context(
    resolution: DiscriminatorAuditResolution,
) -> MechanismDiscriminatorContext:
    """Project complete validated lineage into a compact critic-facing contract."""

    final = resolution.final_audit
    final_candidates = {item.candidate_id: item for item in final.candidates}
    accepted: list[MechanismAcceptedDiscriminatorContext] = []
    for judgment in final.judgments:
        if judgment.disposition != "accepted":
            continue
        candidate = final_candidates.get(judgment.candidate_id)
        if candidate is None:
            raise ValueError(
                "terminal discriminator judgment has no matching candidate: "
                f"{judgment.candidate_id}"
            )
        accepted.append(
            MechanismAcceptedDiscriminatorContext(
                candidate_id=candidate.candidate_id,
                evidence_id=candidate.evidence_id,
                h1_id=candidate.h1_id,
                h2_id=candidate.h2_id,
                favored_hypothesis_id=candidate.favored_hypothesis_id,
                raw_likelihood_ratio=candidate.raw_likelihood_ratio,
                basis=judgment.basis,
                aligned_prediction_ids=candidate.aligned_prediction_ids,
                accepted_prediction_contrasts=[
                    MechanismPredictionContrastRef(
                        h1_prediction_id=contrast.h1_prediction_id,
                        h2_prediction_id=contrast.h2_prediction_id,
                        contrast_dimension=contrast.contrast_dimension,
                    )
                    for contrast in candidate.accepted_prediction_contrasts
                ],
                audit_reasoning=judgment.reasoning,
            )
        )

    prior_rejections: list[MechanismRejectedDiscriminatorContext] = []
    for attempt in resolution.attempts:
        candidates = {item.candidate_id: item for item in attempt.audit.candidates}
        for judgment in attempt.audit.judgments:
            if judgment.disposition != "rejected":
                continue
            candidate = candidates.get(judgment.candidate_id)
            if candidate is None:
                raise ValueError(
                    "prior discriminator rejection has no matching candidate: "
                    f"{judgment.candidate_id}"
                )
            prior_rejections.append(
                MechanismRejectedDiscriminatorContext(
                    attempt=attempt.attempt,
                    testing_sha256=attempt.testing_sha256,
                    candidate_id=candidate.candidate_id,
                    evidence_id=candidate.evidence_id,
                    h1_id=candidate.h1_id,
                    h2_id=candidate.h2_id,
                    favored_hypothesis_id=candidate.favored_hypothesis_id,
                    basis=judgment.basis,
                    aligned_prediction_ids=candidate.aligned_prediction_ids,
                    failure_class=judgment.failure_class,
                    audit_reasoning=judgment.reasoning,
                    repair_instruction=judgment.repair_instruction,
                )
            )

    return MechanismDiscriminatorContext(
        resolution_sha256=discriminator_resolution_sha256(resolution),
        terminal_testing_sha256=final.testing_sha256,
        attempts=[
            MechanismDiscriminatorAttemptSummary(
                attempt=attempt.attempt,
                testing_sha256=attempt.testing_sha256,
                reviewer_model=attempt.audit.reviewer_model,
                accepted_count=attempt.audit.accepted_count,
                rejected_count=attempt.audit.rejected_count,
            )
            for attempt in resolution.attempts
        ],
        accepted=accepted,
        prior_rejections=prior_rejections,
    )


def _mechanism_audit_evidence(
    extraction: ExtractionResult,
    *,
    bounded_transport: bool = False,
) -> list[dict[str, object]]:
    """Project complete evidence identity with quote prose only in the full form."""

    return [
        {
            "id": item.id,
            "description": item.description,
            **(
                {"source_span_id": item.source_span_id}
                if bounded_transport
                else {"source_quote": item.source_quote or item.source_text[:500]}
            ),
            "source_id": item.source_id,
            "source_group": item.source_group,
            "source_genre": item.source_genre,
            "approximate_date": item.approximate_date,
            "trace_production_relevance": item.trace_production_relevance,
        }
        for item in extraction.evidence
    ]


def _mechanism_audit_discriminator_json(
    context: MechanismDiscriminatorContext,
    *,
    bounded_transport: bool = False,
) -> str:
    """Serialize exact historical context or its complete compact decision inventory."""

    if not bounded_transport:
        return context.model_dump_json(indent=2)
    payload = context.model_dump(mode="json")
    payload["transport"] = (
        "Complete discriminator decision inventory. Repeated prior-rejection prose is "
        "omitted; candidate identity, attempt, lineage hashes, basis, failure class, "
        "favored rival, and prediction links remain complete."
    )
    payload["prior_rejections"] = [
        {
            key: value
            for key, value in item.items()
            if key not in {"audit_reasoning", "repair_instruction"}
        }
        for item in payload["prior_rejections"]
    ]
    return json.dumps(payload, indent=2)


def _render_mechanism_critic_prompt(
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    discriminator_context: MechanismDiscriminatorContext,
    repair_context: MechanismRepairContext,
    *,
    source_scope_context: str | None,
    bounded_transport: bool = False,
) -> str:
    evidence = _mechanism_audit_evidence(
        extraction,
        bounded_transport=bounded_transport,
    )
    hypotheses = [
        {
            "id": item.id,
            "description": item.description,
            "causal_mechanism": item.causal_mechanism,
            "observable_predictions": [
                prediction.model_dump()
                for prediction in item.observable_predictions
            ],
        }
        for item in hypothesis_space.hypotheses
    ]
    expected_trace_hash = mechanism_trace_sha256(trace)
    return render_prompt(
        PROMPTS_DIR / "pass_mechanism_audit.yaml",
        research_question=hypothesis_space.research_question,
        mechanism_trace_sha256=expected_trace_hash,
        mechanism_trace_json=trace.model_dump_json(indent=2),
        extraction_structure_json=json.dumps(
            {
                "events": [item.model_dump() for item in extraction.events],
                "mechanisms": [item.model_dump() for item in extraction.mechanisms],
                "grounded_causal_edges": [
                    item.model_dump() for item in extraction.causal_edges
                ],
            },
            indent=2,
        ),
        evidence_json=json.dumps(evidence, indent=2),
        hypotheses_json=json.dumps(hypotheses, indent=2),
        discriminator_audit_json=_mechanism_audit_discriminator_json(
            discriminator_context,
            bounded_transport=bounded_transport,
        ),
        repair_context_json=repair_context.model_dump_json(indent=2),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )[0]["content"]


def _bounded_mechanism_critic_prompt(
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    discriminator_context: MechanismDiscriminatorContext,
    repair_context: MechanismRepairContext,
    *,
    source_scope_context: str | None,
    max_chars: int = MECHANISM_AUDIT_CONTEXT_MAX_CHARS,
) -> tuple[str, bool]:
    """Preserve safe historical prompts and bound only oversized critic transport."""

    if max_chars <= 0:
        raise ValueError("mechanism audit context max_chars must be greater than 0")
    full = _render_mechanism_critic_prompt(
        trace,
        extraction,
        hypothesis_space,
        discriminator_context,
        repair_context,
        source_scope_context=source_scope_context,
    )
    if len(full) <= max_chars:
        return full, False
    compact = _render_mechanism_critic_prompt(
        trace,
        extraction,
        hypothesis_space,
        discriminator_context,
        repair_context,
        source_scope_context=source_scope_context,
        bounded_transport=True,
    )
    if len(compact) > max_chars:
        raise ValueError(
            "compact mechanism audit context exceeds the context-safe transport "
            f"boundary: {len(compact)} > {max_chars} characters; hierarchical "
            "mechanism audit batching is required"
        )
    return compact, True


def material_mechanism_findings(critique: MechanismCritique) -> list[str]:
    """Return stage/omission findings that require a replacement DAG."""

    findings = [
        f"stage:{item.stage_id}"
        for item in critique.stage_judgments
        if item.disposition == "material_revision_required"
    ]
    findings.extend(
        f"{item.target_type}:{item.finding_id}"
        for item in critique.omission_findings
        if item.severity == "material"
    )
    findings.extend(
        f"constraint:{item.constraint_id}"
        for item in critique.repair_constraint_judgments
        if item.disposition == "unsatisfied"
    )
    return findings


def _mechanism_repair_constraint(
    *,
    originating_attempt: int,
    constraint_type: Literal[
        "resolve_material_finding",
        "preserve_accepted_stage",
    ],
    target_kind: str,
    target_id: str,
    finding_basis: str,
    required_action: str,
    evidence_ids: list[str],
    prediction_ids: list[str],
    missing_test: str | None,
) -> MechanismRepairConstraint:
    body = {
        "originating_attempt": originating_attempt,
        "constraint_type": constraint_type,
        "target_kind": target_kind,
        "target_id": target_id,
        "finding_basis": finding_basis,
        "required_action": required_action,
        "evidence_ids": sorted(evidence_ids),
        "prediction_ids": sorted(prediction_ids),
        "missing_test": missing_test,
    }
    encoded = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    basis_sha256 = hashlib.sha256(encoded).hexdigest()
    return MechanismRepairConstraint.model_validate(
        body
        | {
            "constraint_id": f"mrc_{basis_sha256[:24]}",
            "basis_sha256": basis_sha256,
        }
    )


def build_mechanism_repair_context(
    attempts: list[MechanismAuditAttempt],
) -> MechanismRepairContext:
    """Compile material findings and accepted stages into a stable ledger."""

    constraints: list[MechanismRepairConstraint] = []
    for attempt in attempts:
        critique = attempt.critique
        if not material_mechanism_findings(critique):
            continue
        constraints.extend(
            _mechanism_repair_constraint(
                originating_attempt=attempt.attempt,
                constraint_type="resolve_material_finding",
                target_kind="stage",
                target_id=judgment.stage_id,
                finding_basis=judgment.reasoning,
                required_action=judgment.recommendation,
                evidence_ids=judgment.evidence_ids,
                prediction_ids=judgment.prediction_ids,
                missing_test=judgment.missing_test,
            )
            for judgment in critique.stage_judgments
            if judgment.disposition == "material_revision_required"
        )
        constraints.extend(
            _mechanism_repair_constraint(
                originating_attempt=attempt.attempt,
                constraint_type="resolve_material_finding",
                target_kind=finding.target_type,
                target_id=finding.finding_id,
                finding_basis=finding.description,
                required_action=finding.recommendation,
                evidence_ids=finding.evidence_ids,
                prediction_ids=finding.prediction_ids,
                missing_test=finding.missing_test,
            )
            for finding in critique.omission_findings
            if finding.severity == "material"
        )
        candidate_stages = {
            stage.stage_id: stage
            for stage in attempt.candidate_mechanism_trace.stages
        }
        constraints.extend(
            _mechanism_repair_constraint(
                originating_attempt=attempt.attempt,
                constraint_type="preserve_accepted_stage",
                target_kind="stage",
                target_id=judgment.stage_id,
                finding_basis=(
                    "Accepted observed stage content: "
                    f"{candidate_stages[judgment.stage_id].label}. "
                    f"{candidate_stages[judgment.stage_id].description}"
                ),
                required_action=(
                    "Preserve this accepted observed content in the replacement. "
                    "It may be renumbered, merged, or split only if every cited "
                    "proposition remains explicit and evidence-grounded."
                ),
                evidence_ids=candidate_stages[judgment.stage_id].evidence_ids,
                prediction_ids=candidate_stages[judgment.stage_id].prediction_ids,
                missing_test=None,
            )
            for judgment in critique.stage_judgments
            if judgment.disposition == "accepted"
        )
    ids = [item.constraint_id for item in constraints]
    if len(ids) != len(set(ids)):
        raise ValueError("mechanism repair context contains duplicate constraints")
    return MechanismRepairContext(constraints=constraints)


def merge_mechanism_repair_contexts(
    *contexts: MechanismRepairContext,
) -> MechanismRepairContext:
    """Combine independently sourced constraints without losing exact identity."""

    constraints = [
        constraint.model_copy(deep=True)
        for context in contexts
        for constraint in context.constraints
    ]
    ids = [constraint.constraint_id for constraint in constraints]
    if len(ids) != len(set(ids)):
        raise ValueError("mechanism repair contexts contain duplicate constraints")
    return MechanismRepairContext(constraints=constraints)


def mechanism_repair_constraint_sha256(
    constraint: MechanismRepairConstraint,
) -> str:
    """Hash the semantic body of one repair constraint."""

    payload = constraint.model_dump(
        mode="json",
        exclude={"constraint_id", "basis_sha256"},
    )
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def normalize_mechanism_edge_dispositions(
    critique: MechanismCritique,
    trace: MechanismTraceResult,
) -> MechanismCritique:
    """Derive the redundant accept/weaken label from the status recommendation."""

    edge_by_id = {item.edge_id: item for item in trace.edges}
    judgments = []
    for judgment in critique.edge_judgments:
        candidate = edge_by_id.get(judgment.edge_id)
        if candidate is None:
            judgments.append(judgment)
            continue
        disposition = (
            "accepted"
            if judgment.recommended_status == candidate.status
            else "weaken"
        )
        judgments.append(
            judgment.model_copy(update={"disposition": disposition}, deep=True)
        )
    return critique.model_copy(update={"edge_judgments": judgments}, deep=True)


def require_complete_publication_edge_reasoning(
    critique: MechanismCritique,
) -> MechanismCritique:
    """Require the live semantic critic to author final prose for every edge."""

    missing = [
        judgment.edge_id
        for judgment in critique.edge_judgments
        if judgment.replacement_reasoning is None
    ]
    if missing:
        raise ValueError(
            "mechanism critique must provide publication-ready "
            "replacement_reasoning for every edge; missing="
            f"{sorted(missing)}"
        )
    return critique


def require_mechanism_critique_integrity(
    critique: MechanismCritique,
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    repair_context: MechanismRepairContext | None = None,
) -> MechanismCritique:
    """Require exact candidate binding, complete coverage, and conservative advice."""

    repair_context = repair_context or MechanismRepairContext(constraints=[])
    expected_hash = mechanism_trace_sha256(trace)
    if critique.mechanism_trace_sha256 != expected_hash:
        raise ValueError(
            "mechanism critique is stale for the candidate trace "
            f"(critique={critique.mechanism_trace_sha256}, candidate={expected_hash})"
        )
    stage_by_id = {item.stage_id: item for item in trace.stages}
    edge_by_id = {item.edge_id: item for item in trace.edges}
    stage_ids = [item.stage_id for item in critique.stage_judgments]
    edge_ids = [item.edge_id for item in critique.edge_judgments]
    if len(stage_ids) != len(set(stage_ids)):
        raise ValueError("mechanism critique contains duplicate stage judgments")
    if len(edge_ids) != len(set(edge_ids)):
        raise ValueError("mechanism critique contains duplicate edge judgments")
    if set(stage_ids) != set(stage_by_id):
        raise ValueError(
            "mechanism critique stage coverage mismatch: "
            f"expected={sorted(stage_by_id)}, actual={sorted(stage_ids)}"
        )
    if set(edge_ids) != set(edge_by_id):
        raise ValueError(
            "mechanism critique edge coverage mismatch: "
            f"expected={sorted(edge_by_id)}, actual={sorted(edge_ids)}"
        )
    constraint_by_id = {
        item.constraint_id: item for item in repair_context.constraints
    }
    constraint_judgment_ids = [
        item.constraint_id for item in critique.repair_constraint_judgments
    ]
    if len(constraint_judgment_ids) != len(set(constraint_judgment_ids)):
        raise ValueError(
            "mechanism critique contains duplicate repair constraint judgments"
        )
    if set(constraint_judgment_ids) != set(constraint_by_id):
        raise ValueError(
            "mechanism critique repair constraint coverage mismatch: "
            f"expected={sorted(constraint_by_id)}, "
            f"actual={sorted(constraint_judgment_ids)}"
        )
    for constraint_judgment in critique.repair_constraint_judgments:
        constraint = constraint_by_id[constraint_judgment.constraint_id]
        unknown_stages = set(
            constraint_judgment.satisfied_by_stage_ids
        ) - set(stage_by_id)
        unknown_edges = set(
            constraint_judgment.satisfied_by_edge_ids
        ) - set(edge_by_id)
        if unknown_stages or unknown_edges:
            raise ValueError(
                f"mechanism constraint judgment {constraint_judgment.constraint_id} "
                "references unknown candidate objects: "
                f"stages={sorted(unknown_stages)}, edges={sorted(unknown_edges)}"
            )
        if constraint_judgment.disposition != "satisfied":
            continue
        if (
            constraint.target_kind == "stage"
            and not constraint_judgment.satisfied_by_stage_ids
        ):
            raise ValueError(
                f"satisfied stage constraint {constraint.constraint_id} "
                "requires a candidate stage"
            )
        if (
            constraint.target_kind == "transition"
            and not constraint_judgment.satisfied_by_edge_ids
        ):
            raise ValueError(
                f"satisfied transition constraint {constraint.constraint_id} "
                "requires a candidate edge"
            )
        represented_stages = [
            stage_by_id[stage_id]
            for stage_id in constraint_judgment.satisfied_by_stage_ids
        ]
        represented_edges = [
            edge_by_id[edge_id]
            for edge_id in constraint_judgment.satisfied_by_edge_ids
        ]
        represented_evidence = (
            {
                evidence_id
                for stage in represented_stages
                for evidence_id in stage.evidence_ids
            }
            if constraint.target_kind == "stage"
            else (
                {
                    evidence_id
                    for edge in represented_edges
                    for evidence_id in edge.evidence_ids
                }
                | {
                    evidence_id
                    for stage in represented_stages
                    for evidence_id in stage.evidence_ids
                }
            )
        )
        represented_predictions = {
            prediction_id
            for stage in represented_stages
            for prediction_id in stage.prediction_ids
        }
        missing_evidence = set(constraint.evidence_ids) - represented_evidence
        missing_predictions = (
            set(constraint.prediction_ids) - represented_predictions
        )
        if missing_evidence or missing_predictions:
            raise ValueError(
                f"satisfied mechanism constraint {constraint.constraint_id} "
                "does not retain its grounding on the referenced candidate objects: "
                f"evidence={sorted(missing_evidence)}, "
                f"predictions={sorted(missing_predictions)}"
            )

    for judgment in critique.edge_judgments:
        edge = edge_by_id[judgment.edge_id]
        if judgment.recommended_status not in _ALLOWED_FINAL_STATUSES[edge.status]:
            raise ValueError(
                f"mechanism critique cannot strengthen {edge.edge_id} from "
                f"{edge.status} to {judgment.recommended_status}"
            )
        if judgment.disposition == "accepted":
            if judgment.recommended_status != edge.status:
                raise ValueError(
                    f"accepted edge judgment {edge.edge_id} changes its status"
                )
        elif judgment.recommended_status == edge.status:
            raise ValueError(
                f"weaken edge judgment {edge.edge_id} retains its original status"
            )

    known_evidence = {item.id for item in extraction.evidence}
    known_hypotheses = {item.id for item in hypothesis_space.hypotheses}
    known_predictions = {
        prediction.id
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
    }
    finding_ids = [item.finding_id for item in critique.omission_findings]
    if len(finding_ids) != len(set(finding_ids)):
        raise ValueError("mechanism critique contains duplicate omission finding IDs")
    terminal_acceptance = any(
        constraint.constraint_type == "enforce_terminal_constraint"
        for constraint in repair_context.constraints
    )
    for stage_judgment in critique.stage_judgments:
        candidate_stage = stage_by_id[stage_judgment.stage_id]
        if (
            terminal_acceptance
            and candidate_stage.status != "observed"
            and stage_judgment.disposition != "material_revision_required"
        ):
            raise ValueError(
                f"non-observed mechanism stage {candidate_stage.stage_id} must "
                "require material revision before final acceptance"
            )
        unknown_evidence = set(stage_judgment.evidence_ids) - known_evidence
        unknown_predictions = set(stage_judgment.prediction_ids) - known_predictions
        if unknown_evidence or unknown_predictions:
            raise ValueError(
                f"mechanism stage judgment {stage_judgment.stage_id} cites unknown IDs: "
                f"evidence={sorted(unknown_evidence)}, "
                f"predictions={sorted(unknown_predictions)}"
            )
    for finding in critique.omission_findings:
        unknown_evidence = set(finding.evidence_ids) - known_evidence
        unknown_hypotheses = set(finding.hypothesis_ids) - known_hypotheses
        unknown_predictions = set(finding.prediction_ids) - known_predictions
        if unknown_evidence or unknown_hypotheses or unknown_predictions:
            raise ValueError(
                f"mechanism omission {finding.finding_id} cites unknown IDs: "
                f"evidence={sorted(unknown_evidence)}, "
                f"hypotheses={sorted(unknown_hypotheses)}, "
                f"predictions={sorted(unknown_predictions)}"
            )
        if finding.severity == "material" and finding.target_type == "stage":
            grounding = set(finding.evidence_ids)
            represented_by = [
                stage.stage_id
                for stage in trace.stages
                if grounding.issubset(stage.evidence_ids)
            ]
            if represented_by:
                raise ValueError(
                    f"material stage omission {finding.finding_id} reuses grounding "
                    f"already contained by candidate stage(s) {represented_by}; "
                    "use a material stage judgment to split or revise represented content"
                )
    return critique


def apply_mechanism_critique(
    trace: MechanismTraceResult,
    critique: MechanismCritique,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    repair_context: MechanismRepairContext | None = None,
) -> tuple[MechanismTraceResult, list[MechanismAuditCorrection]]:
    """Apply only critic-authorized edge revisions and summary replacements."""

    require_mechanism_critique_integrity(
        critique,
        trace,
        extraction,
        hypothesis_space,
        repair_context,
    )
    if material_mechanism_findings(critique):
        raise MechanismAuditBlockedError(
            "material mechanism findings require a replacement DAG"
        )
    judgments = {item.edge_id: item for item in critique.edge_judgments}
    corrections: list[MechanismAuditCorrection] = []
    edges = []
    for edge in trace.edges:
        judgment = judgments[edge.edge_id]
        if judgment.disposition == "weaken":
            final_reasoning = judgment.replacement_reasoning or judgment.reasoning
            final_missing_test = (
                judgment.missing_test
                if judgment.recommended_status == "unresolved_link"
                else None
            )
        else:
            final_reasoning = judgment.replacement_reasoning or edge.reasoning
            final_missing_test = edge.missing_test
        changed = (
            judgment.recommended_status != edge.status
            or final_reasoning != edge.reasoning
            or final_missing_test != edge.missing_test
        )
        if not changed:
            edges.append(edge.model_copy(deep=True))
            continue
        corrections.append(
            MechanismAuditCorrection(
                edge_id=edge.edge_id,
                from_status=edge.status,
                to_status=judgment.recommended_status,
                reasoning=judgment.reasoning,
            )
        )
        edges.append(
            edge.model_copy(
                update={
                    "status": judgment.recommended_status,
                    "reasoning": final_reasoning,
                    "missing_test": final_missing_test,
                },
                deep=True,
            )
        )
    return (
        trace.model_copy(
            update={
                "edges": edges,
                "established_summary": critique.recommended_established_summary,
                "unresolved_summary": critique.recommended_unresolved_summary,
            },
            deep=True,
        ),
        corrections,
    )


def _changed_mechanism_objects(
    audited: MechanismTraceResult,
    final: MechanismTraceResult,
) -> list[str]:
    """Name every stage, edge, and summary that differs between two traces."""

    changed: list[str] = []
    audited_stages = {item.stage_id: item for item in audited.stages}
    final_stages = {item.stage_id: item for item in final.stages}
    for stage_id in sorted(set(audited_stages) | set(final_stages)):
        if audited_stages.get(stage_id) != final_stages.get(stage_id):
            changed.append(f"stage:{stage_id}")
    audited_edges = {item.edge_id: item for item in audited.edges}
    final_edges = {item.edge_id: item for item in final.edges}
    for edge_id in sorted(set(audited_edges) | set(final_edges)):
        if audited_edges.get(edge_id) != final_edges.get(edge_id):
            changed.append(f"edge:{edge_id}")
    for field in ("established_summary", "unresolved_summary"):
        if getattr(audited, field) != getattr(final, field):
            changed.append(field)
    if not changed and audited != final:
        changed.append("stage/edge order")
    return changed


def _require_final_trace_matches_audited(
    audited: MechanismTraceResult,
    final: MechanismTraceResult,
    lineage: str,
) -> None:
    """Fail loud, naming each unjudged object, when the final trace left its audit.

    PT-CONTRACT-005: a later pass (the Plan 051 terminal prose patch) rewrote
    edge prose after the bounded audit accepted, so the published trace carried
    stages/edges no audit judgment was bound to while status stayed accepted.
    """

    if final == audited:
        return
    changed = _changed_mechanism_objects(audited, final)
    raise ValueError(
        f"final mechanism trace is not the {lineage}; no mechanism audit judgment "
        f"is bound to the final content of: {', '.join(changed)} "
        f"(audited={mechanism_trace_sha256(audited)}, "
        f"final={mechanism_trace_sha256(final)})"
    )


def changed_mechanism_object_ids(
    candidate: MechanismTraceResult,
    final: MechanismTraceResult,
) -> list[str]:
    """``stage:<id>``/``edge:<id>`` for every final object not byte-identical to the candidate's."""

    candidate_stages = {item.stage_id: item for item in candidate.stages}
    candidate_edges = {item.edge_id: item for item in candidate.edges}
    return [
        f"stage:{stage.stage_id}"
        for stage in final.stages
        if candidate_stages.get(stage.stage_id) != stage
    ] + [
        f"edge:{edge.edge_id}"
        for edge in final.edges
        if candidate_edges.get(edge.edge_id) != edge
    ]


def unjudged_bounded_repair_objects(
    candidate: MechanismTraceResult,
    final: MechanismTraceResult,
    defect_judgments: Sequence[MechanismDefectVerification],
    protected_stage_judgments: Sequence[MechanismProtectedStageVerification],
) -> list[str]:
    """Changed final objects that no resolved/preserved verification judgment names.

    A final object is covered when it is byte-identical to a discovery-candidate
    object (the discovery critique judged every candidate stage and edge), or
    when the closed-world verification of this exact final trace names it as
    resolving a frozen defect or preserving a protected stage.
    """

    judged: set[str] = set()
    for defect_judgment in defect_judgments:
        if defect_judgment.disposition == "resolved":
            judged.update(f"stage:{i}" for i in defect_judgment.satisfied_by_stage_ids)
            judged.update(f"edge:{i}" for i in defect_judgment.satisfied_by_edge_ids)
    for protected in protected_stage_judgments:
        if protected.disposition == "preserved":
            judged.update(f"stage:{i}" for i in protected.preserved_by_stage_ids)
    return [item for item in changed_mechanism_object_ids(candidate, final) if item not in judged]


def _require_bounded_final_trace_coverage(
    candidate: MechanismTraceResult,
    final: MechanismTraceResult,
    verification: MechanismRepairVerification,
) -> None:
    """Require every final stage/edge to carry an audit judgment in the bounded lineage."""

    uncovered = unjudged_bounded_repair_objects(
        candidate,
        final,
        verification.defect_judgments,
        verification.protected_stage_judgments,
    )
    if uncovered:
        raise ValueError(
            "bounded mechanism repair changed objects that neither the discovery "
            "audit nor the closed-world verification judged: "
            + ", ".join(uncovered)
        )


def _require_bounded_repair_integrity(
    resolution: MechanismAuditResolution,
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    initial_repair_context: MechanismRepairContext,
) -> MechanismAuditResolution:
    """Replay a bounded-route resolution: discovery, frozen defects, one targeted repair.

    The bounded route deliberately never re-audits the repaired trace open-world
    (that recursion is what failed to converge). Acceptance instead rests on the
    closed-world verifier, so this recomputes every deterministic step from the
    retained record and requires the verification to bind both the inventory and
    the exact final trace.
    """

    from pt.pass_mechanism_repair_verify import (
        freeze_mechanism_defects,
        require_mechanism_repair_verification_integrity,
    )
    from pt.pass_mechanism_targeted_repair import (
        apply_targeted_mechanism_repair,
        targeted_repair_evidence_ids,
    )

    lineage = resolution.bounded_repair
    assert lineage is not None
    if len(resolution.attempts) != 1:
        raise ValueError("bounded mechanism resolution must retain exactly one discovery audit")
    discovery = resolution.attempts[0]
    if (
        discovery.attempt != 1
        or discovery.action != "initial_audit"
        or discovery.stage_description_patch is not None
        or discovery.graph_patch is not None
    ):
        raise ValueError("bounded mechanism discovery must be a plain initial audit")
    candidate = discovery.candidate_mechanism_trace
    if discovery.candidate_mechanism_trace_sha256 != mechanism_trace_sha256(candidate):
        raise ValueError("bounded mechanism discovery candidate hash is stale")
    require_mechanism_critique_integrity(
        discovery.critique, candidate, extraction, hypothesis_space, initial_repair_context
    )
    if not material_mechanism_findings(discovery.critique):
        raise ValueError("bounded repair lineage recorded without a material discovery finding")
    expected_constraints = merge_mechanism_repair_contexts(
        initial_repair_context,
        build_mechanism_repair_context(resolution.attempts),
    ).constraints
    if resolution.repair_constraints != expected_constraints:
        raise ValueError(
            "mechanism repair constraint ledger does not match retained attempts"
        )
    if resolution.final_critique != discovery.critique:
        raise ValueError("bounded mechanism final critique must be the discovery critique")
    inventory = freeze_mechanism_defects(candidate, discovery.critique, initial_repair_context)
    if lineage.defect_inventory != inventory:
        raise ValueError("bounded mechanism defect inventory is not the frozen discovery result")
    expected_trace = apply_targeted_mechanism_repair(
        candidate,
        inventory,
        discovery.critique,
        lineage.targeted_repair,
        extraction,
        hypothesis_space,
        permitted_evidence_ids=targeted_repair_evidence_ids(candidate, inventory),
    )
    _require_final_trace_matches_audited(
        expected_trace, trace, "deterministic targeted repair result"
    )
    if resolution.final_mechanism_trace_sha256 != mechanism_trace_sha256(trace):
        raise ValueError("mechanism audit resolution is stale for the final trace")
    require_mechanism_repair_verification_integrity(lineage.verification, inventory, trace)
    _require_bounded_final_trace_coverage(candidate, trace, lineage.verification)
    if lineage.verification.status != "accepted":
        raise MechanismAuditBlockedError("bounded mechanism repair verification is blocked")
    if resolution.corrections:
        raise ValueError("bounded mechanism repair records no critique corrections")
    return resolution


def require_mechanism_audit_integrity(
    resolution: MechanismAuditResolution | None,
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    initial_repair_context: MechanismRepairContext | None = None,
) -> MechanismAuditResolution:
    """Require accepted lineage bound to the exact final mechanism trace."""

    from pt.pass_mechanism import require_mechanism_trace_integrity

    require_mechanism_trace_integrity(trace, extraction, hypothesis_space)
    if resolution is None:
        raise ValueError("mechanism audit resolution is required")
    retained_initial_context = MechanismRepairContext(
        constraints=[
            constraint.model_copy(deep=True)
            for constraint in resolution.repair_constraints
            if constraint.originating_attempt == 0
        ]
    )
    for constraint in retained_initial_context.constraints:
        expected_basis = mechanism_repair_constraint_sha256(constraint)
        if constraint.basis_sha256 != expected_basis or constraint.constraint_id != (
            f"mrc_{expected_basis[:24]}"
        ):
            raise ValueError(
                f"external mechanism repair constraint {constraint.constraint_id} "
                "has stale identity or content hash"
            )
    if initial_repair_context is None:
        initial_repair_context = retained_initial_context
    elif initial_repair_context != retained_initial_context:
        raise ValueError(
            "mechanism audit initial repair context does not match retained "
            "external constraints"
        )
    if resolution.status != "accepted":
        raise MechanismAuditBlockedError("mechanism audit resolution is blocked")
    if resolution.bounded_repair is not None:
        return _require_bounded_repair_integrity(
            resolution, trace, extraction, hypothesis_space, initial_repair_context
        )
    for index, attempt in enumerate(resolution.attempts, start=1):
        if attempt.attempt != index:
            raise ValueError("mechanism audit attempts are not consecutively numbered")
        expected_action = (
            "initial_audit"
            if index == 1
            else (
                "graph_patch_audit"
                if attempt.graph_patch is not None
                else (
                    "stage_description_patch_audit"
                    if attempt.stage_description_patch is not None
                    else "omission_repair_audit"
                )
            )
        )
        if attempt.action != expected_action:
            raise ValueError(
                f"mechanism audit attempt {index} has invalid action {attempt.action}"
            )
        if attempt.stage_description_patch is not None:
            if index == 1:
                raise ValueError("initial mechanism audit cannot contain a stage patch")
            from pt.pass_mechanism_patch import (
                apply_mechanism_stage_description_patch,
            )

            source_attempt = resolution.attempts[index - 2]
            expected_candidate = apply_mechanism_stage_description_patch(
                source_attempt.candidate_mechanism_trace,
                source_attempt.critique,
                attempt.stage_description_patch,
            )
            if attempt.candidate_mechanism_trace != expected_candidate:
                raise ValueError(
                    f"mechanism audit attempt {index} is not the deterministic "
                    "result of its retained stage-description patch"
                )
        if attempt.graph_patch is not None:
            if index == 1:
                raise ValueError("initial mechanism audit cannot contain a graph patch")
            from pt.pass_mechanism_graph_patch import apply_mechanism_graph_patch

            source_attempt = resolution.attempts[index - 2]
            expected_candidate = apply_mechanism_graph_patch(
                source_attempt.candidate_mechanism_trace,
                source_attempt.critique,
                attempt.graph_patch,
            )
            if attempt.candidate_mechanism_trace != expected_candidate:
                raise ValueError(
                    f"mechanism audit attempt {index} is not the deterministic "
                    "result of its retained graph patch"
                )
        candidate_hash = mechanism_trace_sha256(attempt.candidate_mechanism_trace)
        if attempt.candidate_mechanism_trace_sha256 != candidate_hash:
            raise ValueError(
                f"mechanism audit attempt {index} candidate hash is stale"
            )
        require_mechanism_critique_integrity(
            attempt.critique,
            attempt.candidate_mechanism_trace,
            extraction,
            hypothesis_space,
            merge_mechanism_repair_contexts(
                initial_repair_context,
                build_mechanism_repair_context(resolution.attempts[: index - 1]),
            ),
        )
        if index < len(resolution.attempts) and not material_mechanism_findings(
            attempt.critique
        ):
            raise ValueError(
                f"mechanism audit attempt {index} continued without a material finding"
            )
    expected_constraints = merge_mechanism_repair_contexts(
        initial_repair_context,
        build_mechanism_repair_context(resolution.attempts),
    ).constraints
    if resolution.repair_constraints != expected_constraints:
        raise ValueError(
            "mechanism repair constraint ledger does not match retained attempts"
        )
    if resolution.final_critique != resolution.attempts[-1].critique:
        raise ValueError("final mechanism critique does not match the terminal attempt")
    terminal_candidate_hash = resolution.attempts[-1].candidate_mechanism_trace_sha256
    if terminal_candidate_hash != resolution.final_critique.mechanism_trace_sha256:
        raise ValueError("terminal mechanism attempt and critique hashes disagree")
    if material_mechanism_findings(resolution.final_critique):
        raise MechanismAuditBlockedError(
            "accepted mechanism resolution retains material findings"
        )
    expected_trace, expected_corrections = apply_mechanism_critique(
        resolution.attempts[-1].candidate_mechanism_trace,
        resolution.final_critique,
        extraction,
        hypothesis_space,
        merge_mechanism_repair_contexts(
            initial_repair_context,
            build_mechanism_repair_context(resolution.attempts[:-1]),
        ),
    )
    _require_final_trace_matches_audited(
        expected_trace, trace, "deterministic terminal critique result"
    )
    final_hash = mechanism_trace_sha256(trace)
    if resolution.final_mechanism_trace_sha256 != final_hash:
        raise ValueError(
            "mechanism audit resolution is stale for the final trace "
            f"(resolution={resolution.final_mechanism_trace_sha256}, final={final_hash})"
        )
    if resolution.corrections != expected_corrections:
        raise ValueError(
            "mechanism correction lineage does not match the terminal critique"
        )
    return resolution


def run_mechanism_critic(
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    testing: TestingResult,
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    model: str | None = None,
    trace_id: str | None = None,
    source_scope_context: str | None = None,
    repair_context: MechanismRepairContext | None = None,
    num_retries: int | None = None,
    validation_repair_attempts: int | None = None,
    validation_artifact_dir: str | Path | None = None,
) -> MechanismCritique:
    """Run a separate corpus-bounded semantic review over one candidate DAG."""

    repair_context = repair_context or MechanismRepairContext(constraints=[])
    validated_resolution = require_discriminator_audit_integrity(
        discriminator_resolution,
        extraction,
        hypothesis_space,
        partition_audit,
        testing,
    )
    discriminator_context = build_mechanism_discriminator_context(
        validated_resolution
    )
    trace_id = default_trace_id(trace_id)
    expected_trace_hash = mechanism_trace_sha256(trace)
    base_prompt, _ = _bounded_mechanism_critic_prompt(
        trace,
        extraction,
        hypothesis_space,
        discriminator_context,
        repair_context,
        source_scope_context=source_scope_context,
    )
    if validation_repair_attempts is not None and (
        isinstance(validation_repair_attempts, bool)
        or not isinstance(validation_repair_attempts, int)
        or validation_repair_attempts < 0
    ):
        raise ValueError(
            "validation_repair_attempts must be a non-negative integer or None"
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
    resolved_validation_repairs = (
        MAX_VALIDATION_REPAIRS
        if validation_repair_attempts is None
        else validation_repair_attempts
    )
    response_model = create_model(
        "MechanismCritiqueResponse",
        __base__=MechanismCritique,
        mechanism_trace_sha256=(Literal[expected_trace_hash], ...),
    )
    prompt = base_prompt
    for attempt in range(resolved_validation_repairs + 1):
        raw = call_llm(
            prompt,
            response_model,
            task="process_tracing.mechanism_audit",
            trace_id=(
                trace_id
                if attempt == 0
                else f"{trace_id}-validation-repair{attempt}"
            ),
            **kwargs,
        )
        try:
            critique = normalize_mechanism_edge_dispositions(
                MechanismCritique.model_validate(raw.model_dump()),
                trace,
            )
            require_complete_publication_edge_reasoning(critique)
            return require_mechanism_critique_integrity(
                critique,
                trace,
                extraction,
                hypothesis_space,
                repair_context,
            )
        except ValueError as exc:
            candidate = raw.model_dump(mode="json")
            if validation_artifact_dir is not None:
                artifact_dir = Path(validation_artifact_dir)
                artifact_dir.mkdir(parents=True, exist_ok=True)
                trace_slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", trace_id).strip(
                    "._"
                )
                artifact_path = artifact_dir / (
                    f"{trace_slug or 'mechanism-audit'}_validation_attempt_"
                    f"{attempt + 1:02d}.json"
                )
                artifact_path.write_text(
                    json.dumps(
                        {
                            "attempt": attempt + 1,
                            "status": "domain_validation_failed",
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "candidate": candidate,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            if attempt >= resolved_validation_repairs:
                raise
            prompt = (
                base_prompt
                + "\n\n## Validation repair required\n"
                + "The previous response passed the provider's native JSON Schema "
                + "boundary but failed the following domain validation:\n"
                + str(exc)
                + "\n\n## Previous schema-valid critique\n"
                + json.dumps(candidate, indent=2)
                + "\n\nReturn the complete corrected critique for the same candidate "
                + "hash. Preserve every judgment and grounding reference not "
                + "implicated by the validation error. Reconcile only the invalid "
                + "content; do not return a partial patch and do not silently drop "
                + "otherwise valid review findings."
            )
    raise RuntimeError("mechanism critic validation failed without raising")


def run_mechanism_edge_prose_audit(
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    *,
    edge_id: str,
    repair_context: MechanismRepairContext,
    model: str | None = None,
    trace_id: str | None = None,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
) -> MechanismEdgeProseAudit:
    """Audit one changed displayed edge without requesting a full-DAG response."""

    edge_by_id = {edge.edge_id: edge for edge in trace.edges}
    edge = edge_by_id.get(edge_id)
    if edge is None:
        raise ValueError(f"focused mechanism audit references unknown edge {edge_id}")
    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    endpoint_stages = [
        stage_by_id[edge.source_stage_id],
        stage_by_id[edge.target_stage_id],
    ]
    relevant_evidence_ids = set(edge.evidence_ids)
    relevant_evidence_ids.update(
        evidence_id
        for stage in endpoint_stages
        for evidence_id in stage.evidence_ids
    )
    relevant_evidence_ids.update(
        evidence_id
        for constraint in repair_context.constraints
        for evidence_id in constraint.evidence_ids
    )
    known_evidence_ids = {item.id for item in extraction.evidence}
    missing_evidence = relevant_evidence_ids - known_evidence_ids
    if missing_evidence:
        raise ValueError(
            "focused mechanism audit references unknown evidence IDs: "
            f"{sorted(missing_evidence)}"
        )
    evidence = [
        {
            "id": item.id,
            "description": item.description,
            "source_quote": item.source_quote or item.source_text[:500],
            "source_id": item.source_id,
            "source_group": item.source_group,
            "source_genre": item.source_genre,
            "approximate_date": item.approximate_date,
        }
        for item in extraction.evidence
        if item.id in relevant_evidence_ids
    ]
    expected_hash = mechanism_trace_sha256(trace)
    response_model = create_model(
        "MechanismEdgeProseAuditResponse",
        __base__=MechanismEdgeProseAudit,
        mechanism_trace_sha256=(Literal[expected_hash], ...),
        edge_id=(Literal[edge_id], ...),
    )
    prompt = render_prompt(
        PROMPTS_DIR / "pass_mechanism_edge_prose_audit.yaml",
        mechanism_trace_sha256=expected_hash,
        edge_json=edge.model_dump_json(indent=2),
        endpoint_stages_json=json.dumps(
            [stage.model_dump(mode="json") for stage in endpoint_stages],
            indent=2,
        ),
        evidence_json=json.dumps(evidence, indent=2),
        repair_context_json=repair_context.model_dump_json(indent=2),
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )[0]["content"]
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
        prompt,
        response_model,
        task="process_tracing.mechanism_edge_prose_audit",
        trace_id=trace_id or uuid4().hex[:8],
        **kwargs,
    )
    audit = MechanismEdgeProseAudit.model_validate(raw.model_dump())
    if audit.edge_judgment.edge_id != edge_id:
        raise ValueError("focused mechanism audit returned the wrong edge judgment")
    unknown_citations = set(audit.evidence_ids) - relevant_evidence_ids
    if unknown_citations:
        raise ValueError(
            "focused mechanism audit cited evidence outside the target boundary: "
            f"{sorted(unknown_citations)}"
        )
    expected_constraints = {
        constraint.constraint_id for constraint in repair_context.constraints
    }
    observed_constraints = {
        judgment.constraint_id for judgment in audit.repair_constraint_judgments
    }
    if len(observed_constraints) != len(audit.repair_constraint_judgments):
        raise ValueError("focused mechanism audit duplicates constraint judgments")
    if observed_constraints != expected_constraints:
        raise ValueError(
            "focused mechanism audit constraint coverage mismatch: "
            f"expected={sorted(expected_constraints)}, "
            f"actual={sorted(observed_constraints)}"
        )
    unknown_stages = {
        stage_id
        for judgment in audit.repair_constraint_judgments
        for stage_id in judgment.satisfied_by_stage_ids
        if stage_id not in stage_by_id
    }
    unknown_edges = {
        candidate_edge_id
        for judgment in audit.repair_constraint_judgments
        for candidate_edge_id in judgment.satisfied_by_edge_ids
        if candidate_edge_id not in edge_by_id
    }
    if unknown_stages or unknown_edges:
        raise ValueError(
            "focused mechanism audit cites unknown candidate objects: "
            f"stages={sorted(unknown_stages)}, edges={sorted(unknown_edges)}"
        )
    return audit
