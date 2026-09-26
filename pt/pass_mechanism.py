"""Temporal mechanism DAG elicitation and deterministic integrity checks."""

from __future__ import annotations

import json
import os
import re
from copy import deepcopy
from pathlib import Path
from types import GenericAlias
from typing import Any, Literal

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, create_model

from pt.llm import call_llm
from pt.pass_discriminator_audit import require_discriminator_audit_integrity
from pt.pass_mechanism_audit import build_mechanism_discriminator_context
from pt.schemas import (
    DiscriminatorAuditResolution,
    ExtractionResult,
    HypothesisSpace,
    MechanismEdgeAssessment,
    MechanismEdgeStatus,
    MechanismStage,
    MechanismStageStatus,
    MechanismStageType,
    MechanismTraceResult,
    PartitionAudit,
    TestingResult,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs

MAX_VALIDATION_REPAIRS = int(os.getenv("PT_MECHANISM_VALIDATION_REPAIRS", "2"))
MECHANISM_CONTEXT_MAX_CHARS = 250_000


def _deduplicate_reference_ids(
    candidate: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, object]]]:
    """Remove redundant repeated IDs without changing reference-set meaning."""

    normalized = deepcopy(candidate)
    corrections: list[dict[str, object]] = []
    reference_fields = {
        "stages": ("evidence_ids", "prediction_ids", "hypothesis_ids"),
        "edges": ("evidence_ids", "hypothesis_ids"),
    }
    for collection_name, field_names in reference_fields.items():
        for index, item in enumerate(normalized.get(collection_name, [])):
            for field_name in field_names:
                values = item.get(field_name)
                if not isinstance(values, list):
                    continue
                seen: set[object] = set()
                unique_values: list[object] = []
                removed_values: list[object] = []
                for value in values:
                    if value in seen:
                        removed_values.append(value)
                    else:
                        seen.add(value)
                        unique_values.append(value)
                if removed_values:
                    item[field_name] = unique_values
                    corrections.append(
                        {
                            "path": f"{collection_name}[{index}].{field_name}",
                            "removed_repeated_ids": removed_values,
                        }
                    )
    return normalized, corrections


def _literal_enum(values: list[str]) -> Any:
    if not values:
        raise ValueError("mechanism trace cannot constrain an empty ID universe")
    return Literal.__getitem__(tuple(values))


def _response_model(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
) -> type[BaseModel]:
    # Keep provider-facing structured-output schemas compact. Large source packets
    # can contain hundreds of evidence IDs; embedding those IDs as JSON-schema
    # enums in several nested arrays can exceed provider schema-state limits.
    # Exact ID membership remains a deterministic post-parse invariant in
    # require_mechanism_trace_integrity(), so loosening transport types here does
    # not loosen the persisted mechanism contract.
    del extraction, hypothesis_space
    evidence_ids: Any = list[str]
    hypothesis_ids: Any = list[str]
    prediction_ids: Any = list[str]
    stage = create_model(
        "MechanismStageResponse",
        __config__=ConfigDict(extra="forbid"),
        stage_id=(str, Field(pattern=r"^[A-Za-z0-9_-]+$")),
        sequence_index=(int, Field(ge=1)),
        label=(str, Field(min_length=3, max_length=80)),
        description=(str, Field(min_length=8)),
        approximate_date=(str | None, None),
        stage_type=(MechanismStageType, ...),
        status=(MechanismStageStatus, ...),
        evidence_ids=(evidence_ids, Field(min_length=1)),
        prediction_ids=(prediction_ids, Field(default_factory=list)),
        hypothesis_ids=(hypothesis_ids, Field(default_factory=list)),
    )
    edge = create_model(
        "MechanismEdgeResponse",
        __config__=ConfigDict(extra="forbid"),
        edge_id=(str, Field(pattern=r"^[A-Za-z0-9_-]+$")),
        source_stage_id=(str, ...),
        target_stage_id=(str, ...),
        relationship=(str, Field(min_length=1)),
        status=(MechanismEdgeStatus, ...),
        evidence_ids=(evidence_ids, Field(default_factory=list)),
        hypothesis_ids=(hypothesis_ids, Field(min_length=1)),
        reasoning=(str, Field(min_length=12)),
        missing_test=(str | None, None),
    )
    return create_model(
        "MechanismTraceResponse",
        __config__=ConfigDict(extra="forbid"),
        stages=(GenericAlias(list, stage), Field(min_length=2)),
        edges=(GenericAlias(list, edge), Field(min_length=1)),
        established_summary=(
            str,
            Field(
                min_length=20,
                description=(
                    "2-4 plain narrative sentences naming actors, events, and "
                    "transitions in ordinary language for a non-specialist "
                    "reader. Never reference an internal stage/edge ID "
                    "(e.g. 's3', 'e10')."
                ),
            ),
        ),
        unresolved_summary=(
            str,
            Field(
                min_length=20,
                description=(
                    "2-4 plain narrative sentences naming the most important "
                    "contested/unresolved transitions in ordinary language. "
                    "Never reference an internal stage/edge ID (e.g. 's3', "
                    "'e10')."
                ),
            ),
        ),
    )


def require_mechanism_trace_integrity(
    trace: MechanismTraceResult,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
) -> MechanismTraceResult:
    """Reject dangling, backward, disconnected, or incomplete mechanism DAGs."""

    invalid_text_paths: list[str] = []

    def find_invalid_controls(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                find_invalid_controls(item, f"{path}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                find_invalid_controls(item, f"{path}[{index}]")
        elif isinstance(value, str) and any(
            ord(character) < 32 and character not in "\n\r\t"
            for character in value
        ):
            invalid_text_paths.append(path)

    find_invalid_controls(trace.model_dump(mode="python"), "mechanism_trace")
    if invalid_text_paths:
        raise ValueError(
            "mechanism trace contains invalid control characters at: "
            + ", ".join(invalid_text_paths)
        )

    evidence_ids = {item.id for item in extraction.evidence}
    hypothesis_ids = {item.id for item in hypothesis_space.hypotheses}
    prediction_owner = {
        prediction.id: hypothesis.id
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
    }
    expected_indexes = list(range(1, len(trace.stages) + 1))
    actual_indexes = sorted(stage.sequence_index for stage in trace.stages)
    if actual_indexes != expected_indexes:
        raise ValueError(
            "mechanism stage sequence indexes must be contiguous from 1: "
            f"expected={expected_indexes}, actual={actual_indexes}"
        )

    for stage in trace.stages:
        unknown_evidence = set(stage.evidence_ids) - evidence_ids
        if unknown_evidence:
            raise ValueError(
                f"mechanism stage {stage.stage_id} references unknown evidence: "
                f"{sorted(unknown_evidence)}"
            )
        unknown_hypotheses = set(stage.hypothesis_ids) - hypothesis_ids
        if unknown_hypotheses:
            raise ValueError(
                f"mechanism stage {stage.stage_id} references unknown hypotheses: "
                f"{sorted(unknown_hypotheses)}"
            )
        unknown_predictions = set(stage.prediction_ids) - set(prediction_owner)
        if unknown_predictions:
            raise ValueError(
                f"mechanism stage {stage.stage_id} references unknown predictions: "
                f"{sorted(unknown_predictions)}"
            )
        prediction_hypotheses = {
            prediction_owner[prediction_id]
            for prediction_id in stage.prediction_ids
        }
        if not prediction_hypotheses.issubset(set(stage.hypothesis_ids)):
            raise ValueError(
                f"mechanism stage {stage.stage_id} omits prediction-owner hypotheses"
            )

    stage_by_id = {stage.stage_id: stage for stage in trace.stages}
    incoming = {stage.stage_id: 0 for stage in trace.stages}
    outgoing = {stage.stage_id: 0 for stage in trace.stages}
    for edge in trace.edges:
        unknown_evidence = set(edge.evidence_ids) - evidence_ids
        if unknown_evidence:
            raise ValueError(
                f"mechanism edge {edge.edge_id} references unknown evidence: "
                f"{sorted(unknown_evidence)}"
            )
        unknown_hypotheses = set(edge.hypothesis_ids) - hypothesis_ids
        if unknown_hypotheses:
            raise ValueError(
                f"mechanism edge {edge.edge_id} references unknown hypotheses: "
                f"{sorted(unknown_hypotheses)}"
            )
        if edge.source_stage_id not in stage_by_id or edge.target_stage_id not in stage_by_id:
            raise ValueError(f"mechanism edge {edge.edge_id} has a dangling stage endpoint")
        if (
            stage_by_id[edge.source_stage_id].sequence_index
            >= stage_by_id[edge.target_stage_id].sequence_index
        ):
            raise ValueError(f"mechanism edge {edge.edge_id} must point forward in time")
        outgoing[edge.source_stage_id] += 1
        incoming[edge.target_stage_id] += 1

    ordered = sorted(trace.stages, key=lambda item: item.sequence_index)
    disconnected = [
        stage.stage_id
        for index, stage in enumerate(ordered)
        if (index > 0 and incoming[stage.stage_id] == 0)
        or (index < len(ordered) - 1 and outgoing[stage.stage_id] == 0)
    ]
    if disconnected:
        raise ValueError(
            f"mechanism trace contains disconnected stages: {sorted(disconnected)}"
        )
    represented_hypotheses = {
        hypothesis_id
        for edge in trace.edges
        for hypothesis_id in edge.hypothesis_ids
    }
    missing_hypotheses = hypothesis_ids - represented_hypotheses
    if missing_hypotheses:
        raise ValueError(
            "hypotheses without mechanism edges: "
            f"{sorted(missing_hypotheses)}"
        )
    return trace


def _compact_inputs(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    *,
    bounded_transport: bool = False,
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    evidence: list[dict[str, object]] = [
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
    hypotheses: list[dict[str, object]] = [
        {
            "id": item.id,
            "description": item.description,
            "causal_mechanism": item.causal_mechanism,
            "observable_predictions": [
                prediction.model_dump() for prediction in item.observable_predictions
            ],
        }
        for item in hypothesis_space.hypotheses
    ]
    testing_rows: list[dict[str, object]] = [
        {
            "evidence_id": item.evidence_id,
            "relevance": item.relevance,
            "prediction_links": [
                link.model_dump() for link in item.prediction_links
            ],
            **({} if bounded_transport else {"justification": item.justification}),
        }
        for item in testing.evidence_likelihoods
    ]
    return evidence, hypotheses, testing_rows


def _mechanism_discriminator_payload(
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    bounded_transport: bool = False,
) -> dict[str, Any]:
    """Project complete decision identity, dropping repeated prose only when bounded."""

    payload = build_mechanism_discriminator_context(
        discriminator_resolution
    ).model_dump(mode="json")
    if not bounded_transport:
        return payload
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
    return payload


def _render_mechanism_messages(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    critic_context: str | None,
    source_scope_context: str | None,
    bounded_transport: bool = False,
) -> list[dict[str, str]]:
    evidence, hypotheses, testing_rows = _compact_inputs(
        extraction,
        hypothesis_space,
        testing,
        bounded_transport=bounded_transport,
    )
    return render_prompt(
        PROMPTS_DIR / "pass_mechanism_trace.yaml",
        research_question=hypothesis_space.research_question,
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
        testing_json=json.dumps(testing_rows, indent=2),
        discriminator_audit_json=(
            json.dumps(
                _mechanism_discriminator_payload(
                    discriminator_resolution,
                    bounded_transport=True,
                ),
                indent=2,
            )
            if bounded_transport
            else build_mechanism_discriminator_context(
                discriminator_resolution
            ).model_dump_json(indent=2)
        ),
        critic_context=critic_context or "No prior mechanism repair constraints.",
        source_scope_context=(
            source_scope_context.strip()
            if source_scope_context
            else "No source-scope metadata supplied."
        ),
    )


def _bounded_mechanism_messages(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    testing: TestingResult,
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    critic_context: str | None,
    source_scope_context: str | None,
    max_chars: int = MECHANISM_CONTEXT_MAX_CHARS,
) -> tuple[list[dict[str, str]], bool]:
    """Preserve the historical prompt when safe, else bound repeated prose transport."""

    if max_chars <= 0:
        raise ValueError("mechanism context max_chars must be greater than 0")
    full = _render_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        discriminator_resolution,
        critic_context=critic_context,
        source_scope_context=source_scope_context,
    )
    if len(full[0]["content"]) <= max_chars:
        return full, False
    compact = _render_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        discriminator_resolution,
        critic_context=critic_context,
        source_scope_context=source_scope_context,
        bounded_transport=True,
    )
    if len(compact[0]["content"]) > max_chars:
        raise ValueError(
            "compact mechanism context exceeds the context-safe transport boundary: "
            f"{len(compact[0]['content'])} > {max_chars} characters; hierarchical "
            "mechanism batching is required"
        )
    return compact, True


def run_mechanism_trace(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    testing: TestingResult,
    discriminator_resolution: DiscriminatorAuditResolution,
    *,
    model: str | None = None,
    trace_id: str | None = None,
    critic_context: str | None = None,
    source_scope_context: str | None = None,
    num_retries: int | None = None,
    validation_repair_attempts: int | None = None,
    validation_artifact_dir: str | Path | None = None,
) -> MechanismTraceResult:
    """Elicit an edge-level temporal account without upgrading sequence to cause."""

    trace_id = default_trace_id(trace_id)
    require_discriminator_audit_integrity(
        discriminator_resolution,
        extraction,
        hypothesis_space,
        partition_audit,
        testing,
    )
    messages, _ = _bounded_mechanism_messages(
        extraction,
        hypothesis_space,
        testing,
        discriminator_resolution,
        critic_context=critic_context,
        source_scope_context=source_scope_context,
    )
    response_model = _response_model(extraction, hypothesis_space)
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    if num_retries is not None:
        if (
            isinstance(num_retries, bool)
            or not isinstance(num_retries, int)
            or num_retries < 0
        ):
            raise ValueError("num_retries must be a non-negative integer or None")
        kwargs["num_retries"] = num_retries
    if validation_repair_attempts is None:
        validation_repair_attempts = MAX_VALIDATION_REPAIRS
    elif (
        isinstance(validation_repair_attempts, bool)
        or not isinstance(validation_repair_attempts, int)
        or validation_repair_attempts < 0
    ):
        raise ValueError(
            "validation_repair_attempts must be a non-negative integer or None"
        )
    base_prompt = messages[0]["content"]
    prompt = base_prompt
    last_error: ValueError | None = None
    for attempt in range(validation_repair_attempts + 1):
        raw = call_llm(
            prompt,
            response_model,
            task="process_tracing.mechanism_trace",
            trace_id=(trace_id if attempt == 0 else f"{trace_id}-repair{attempt}"),
            **kwargs,
        )
        raw_candidate = raw.model_dump(mode="json")
        candidate, normalizations = _deduplicate_reference_ids(raw_candidate)
        try:
            result = MechanismTraceResult.model_validate(candidate)
            result = require_mechanism_trace_integrity(
                result,
                extraction,
                hypothesis_space,
            )
            if normalizations and validation_artifact_dir is not None:
                artifact_dir = Path(validation_artifact_dir)
                artifact_dir.mkdir(parents=True, exist_ok=True)
                trace_slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", trace_id).strip(
                    "._"
                )
                artifact_path = artifact_dir / (
                    f"{trace_slug or 'mechanism'}_validation_attempt_"
                    f"{attempt + 1:02d}.json"
                )
                artifact_path.write_text(
                    json.dumps(
                        {
                            "attempt": attempt + 1,
                            "status": "deterministic_reference_deduplication",
                            "normalizations": normalizations,
                            "candidate": raw_candidate,
                            "normalized_candidate": candidate,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            return result
        except ValueError as exc:
            last_error = exc
            if validation_artifact_dir is not None:
                artifact_dir = Path(validation_artifact_dir)
                artifact_dir.mkdir(parents=True, exist_ok=True)
                trace_slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", trace_id).strip(
                    "._"
                )
                artifact_path = artifact_dir / (
                    f"{trace_slug or 'mechanism'}_validation_attempt_"
                    f"{attempt + 1:02d}.json"
                )
                artifact_path.write_text(
                    json.dumps(
                        {
                            "attempt": attempt + 1,
                            "status": "domain_validation_failed",
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "candidate": raw_candidate,
                            "normalized_candidate": candidate,
                            "normalizations": normalizations,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            if attempt >= validation_repair_attempts:
                raise
            prompt = (
                base_prompt
                + "\n\n## Validation repair required\n"
                + "The previous response passed the provider's native JSON Schema "
                + "boundary but failed the following domain validation:\n"
                + str(exc)
                + "\n\n## Previous schema-valid candidate\n"
                + json.dumps(raw_candidate, indent=2)
                + "\n\nReturn the complete corrected DAG. Preserve every stage, "
                + "edge, evidence mapping, prediction mapping, and hypothesis "
                + "mapping not implicated by the validation error. Reconcile only "
                + "the invalid structure; do not return a partial patch and do not "
                + "silently drop otherwise valid content. Before returning, scan "
                + "every stage evidence_ids, prediction_ids, and hypothesis_ids "
                + "list and every edge evidence_ids and hypothesis_ids list. Each "
                + "individual list must contain each ID at most once."
            )
    raise RuntimeError(f"mechanism trace validation failed: {last_error}")
