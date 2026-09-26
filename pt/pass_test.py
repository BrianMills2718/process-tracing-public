"""Pass 3: coherent likelihood-vector elicitation (heart of Van Evera).

Every evidence row is elicited as one *vector* across the complete hypothesis
set. Small cases use one call; large matrices use deterministic row/cell-bounded
chunks plus a separate corpus-wide prediction and lineage call. Hypotheses are
never split across chunks, so every pairwise ratio is still derived from one
coherent vector.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Literal, TypedDict

from llm_client import render_prompt
from pydantic import BaseModel, ConfigDict, Field, create_model

from pt.llm import call_llm
from pt.schemas import (
    DiagnosticType,
    EvidenceExclusion,
    EvidenceExclusionReason,
    EvidenceLikelihood,
    EvidencePredictionLink,
    ExtractionResult,
    HypothesisLikelihood,
    HypothesisSpace,
    InferenceDesign,
    LineageType,
    PartitionAudit,
    PredictionClassification,
    TestingResult,
    TraceDependenceGroup,
    TraceDependenceModel,
)
from pt.pass_common import PROMPTS_DIR, default_trace_id, optional_model_kwargs

MAX_VALIDATION_REPAIRS = int(os.getenv("PT_TEST_VALIDATION_REPAIRS", "2"))
TEST_MATRIX_CHUNK_SIZE = int(os.getenv("PT_TEST_MATRIX_CHUNK_SIZE", "30"))
TEST_MATRIX_MAX_CELLS = int(os.getenv("PT_TEST_MATRIX_MAX_CELLS", "60"))
SOURCE_DEPENDENCE_FLOOR = 0.9


class _EvidenceExclusionPlanItem(TypedDict):
    reasons: list[EvidenceExclusionReason]
    related_hypothesis_ids: list[str]


def post_selection_reason_for_design(
    design: InferenceDesign | None,
) -> EvidenceExclusionReason:
    """Return the exclusion reason required by one persisted inference design."""

    if (
        design is not None
        and design.mode == "theory_first"
        and design.theory_evidence_relationship != "independent"
    ):
        return "same_case_theory_reuse"
    return "post_selection_refinement"


def _matrix_batch_size(hypothesis_count: int) -> int:
    """Bound Pass 3 output by rows and evidence-by-hypothesis cells."""

    if hypothesis_count <= 0:
        raise ValueError("testing requires at least one hypothesis")
    if TEST_MATRIX_CHUNK_SIZE <= 0:
        raise ValueError("PT_TEST_MATRIX_CHUNK_SIZE must be greater than zero")
    if TEST_MATRIX_MAX_CELLS <= 0:
        raise ValueError("PT_TEST_MATRIX_MAX_CELLS must be greater than zero")
    return max(
        1,
        min(TEST_MATRIX_CHUNK_SIZE, TEST_MATRIX_MAX_CELLS // hypothesis_count),
    )


def _literal_enum(values: list[str]) -> Any:
    """Build a Literal type from runtime IDs for JSON-schema enum enforcement."""
    if not values:
        raise ValueError("cannot build enum schema from an empty id list")
    return Literal.__getitem__(tuple(values))


def _testing_response_model(
    *,
    evidence_ids: list[str],
    hypothesis_ids: list[str],
    prediction_ids: list[str],
    output: Literal["full", "matrix", "lineage"] = "full",
) -> type[BaseModel]:
    """Create an LLM-facing schema that constrains IDs to this run's contracts."""
    evidence_id_type = _literal_enum(evidence_ids)
    hypothesis_id_type = _literal_enum(hypothesis_ids)
    prediction_id_type = _literal_enum(prediction_ids)

    hypothesis_likelihood = create_model(
        "HypothesisLikelihoodResponse",
        __config__=ConfigDict(extra="forbid"),
        hypothesis_id=(
            hypothesis_id_type,
            Field(description="One of the exact hypothesis ids from this run."),
        ),
        relative_likelihood=(
            float,
            Field(
                gt=0.0,
                allow_inf_nan=False,
                description="Finite positive relative likelihood on the shared evidence-item scale.",
            ),
        ),
        diagnostic_type=(
            DiagnosticType,
            Field(description="Van Evera diagnostic label for this evidence/hypothesis cell."),
        ),
    )
    hypothesis_likelihood_list: Any = list.__class_getitem__(hypothesis_likelihood)
    prediction_link = create_model(
        "EvidencePredictionLinkResponse",
        __config__=ConfigDict(extra="forbid"),
        hypothesis_id=(
            hypothesis_id_type,
            Field(description="Exact owner hypothesis id for the linked prediction."),
        ),
        prediction_id=(
            prediction_id_type,
            Field(description="Exact observable prediction id from this run."),
        ),
        assessment=(
            Literal["observed", "contradicted"],
            Field(description="Whether the evidence observes or contradicts the prediction."),
        ),
        directness=(
            Literal["direct", "indirect"],
            Field(
                description=(
                    "Whether the passage itself bears on the prediction. This is "
                    "provenance for semantic audit, not a numerical admission rule."
                )
            ),
        ),
        reasoning=(
            str,
            Field(min_length=8, description="Why the evidence bears on this prediction."),
        ),
    )
    prediction_link_list: Any = list.__class_getitem__(prediction_link)
    evidence_likelihood = create_model(
        "EvidenceLikelihoodResponse",
        __config__=ConfigDict(extra="forbid"),
        evidence_id=(
            evidence_id_type,
            Field(description="One of the exact evidence ids from this extraction."),
        ),
        hypothesis_likelihoods=(
            hypothesis_likelihood_list,
            Field(description="Exactly one entry per hypothesis id from this run."),
        ),
        relevance=(
            float,
            Field(
                default=1.0,
                ge=0.0,
                le=1.0,
                description="How relevant/discriminating this evidence is.",
            ),
        ),
        justification=(
            str,
            Field(description="Why these relative likelihoods were assigned."),
        ),
        prediction_links=(
            prediction_link_list,
            Field(
                default_factory=list,
                description=(
                    "Exact observable predictions directly or indirectly tested by this "
                    "source-grounded evidence item."
                ),
            ),
        ),
    )
    evidence_id_list: Any = list.__class_getitem__(evidence_id_type)
    evidence_cluster = create_model(
        "EvidenceClusterResponse",
        __config__=ConfigDict(extra="forbid"),
        evidence_ids=(
            evidence_id_list,
            Field(description="Two or more exact evidence ids from this extraction."),
        ),
        reason=(str, Field(description="Why these items are conditionally dependent.")),
        lineage_type=(
            LineageType,
            Field(description="Required classification of the shared evidentiary lineage."),
        ),
        dependence_strength=(
            float,
            Field(
                default=1.0,
                ge=0.0,
                le=1.0,
                allow_inf_nan=False,
                description="How redundant the members are.",
            ),
        ),
    )
    evidence_likelihood_list: Any = list.__class_getitem__(evidence_likelihood)
    evidence_cluster_list: Any = list.__class_getitem__(evidence_cluster)
    dependence_group = create_model(
        "TraceDependenceGroupResponse",
        __config__=ConfigDict(extra="forbid"),
        group_id=(
            str,
            Field(
                pattern=r"^[A-Za-z0-9_-]+$",
                description="Stable group ID unique within this response.",
            ),
        ),
        level=(
            Literal["claim", "event", "author"],
            Field(
                description=(
                    "Semantic lineage level. Source groups are added from grounded "
                    "source IDs by deterministic code."
                )
            ),
        ),
        evidence_ids=(
            evidence_id_list,
            Field(min_length=2, description="Two or more exact evidence IDs."),
        ),
        reason=(str, Field(min_length=8)),
        dependence_strength=(
            float,
            Field(ge=0.0, le=1.0, allow_inf_nan=False),
        ),
    )
    dependence_group_list: Any = list.__class_getitem__(dependence_group)
    fields: dict[str, Any] = {}
    if output in {"full", "matrix"}:
        fields["evidence_likelihoods"] = (
            evidence_likelihood_list,
            Field(description="Per-evidence likelihood vectors across all hypotheses."),
        )
    if output == "full":
        fields["dependence_clusters"] = (
            evidence_cluster_list,
            Field(
                default_factory=list,
                description="Groups of conditionally-dependent evidence items.",
            ),
        )
    if output in {"full", "lineage"}:
        fields["dependence_groups"] = (
            dependence_group_list,
            Field(
                description=(
                    "Claim-, event-, and author-level nested dependence groups. "
                    "Return an empty list only when the evidence has no such shared lineage."
                ),
            ),
        )
        fields["prediction_classifications"] = (
            list[PredictionClassification],
            Field(
                description="Complete Van Evera classification of every hypothesis prediction.",
            ),
        )
    model_name = {
        "full": "TestingResponse",
        "matrix": "TestingMatrixResponse",
        "lineage": "TestingLineageResponse",
    }[output]
    return create_model(
        model_name,
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


def _source_group_id(source_id: str) -> str:
    """Return a stable schema-safe group identifier for one source ID."""

    normalized = re.sub(r"[^A-Za-z0-9_-]+", "_", source_id).strip("_")
    if not normalized:
        raise ValueError(f"source id cannot form a dependence group id: {source_id!r}")
    return f"source_{normalized}"


def _scope_semantic_groups_to_sources(
    groups: list[TraceDependenceGroup],
    extraction: ExtractionResult,
) -> list[TraceDependenceGroup]:
    """Keep claim/event pooling inside deterministic source boundaries.

    A narrated event can appear in several independent sources, but the current
    scalar hierarchy is nested rather than cross-classified. Preserve the
    model's semantic grouping within each source and leave cross-source
    corroboration independent until the deferred trace-production model exists.
    """

    source_by_evidence = {
        item.id: item.source_id
        for item in extraction.evidence
    }
    scoped: list[TraceDependenceGroup] = []
    for group in groups:
        if group.level not in {"claim", "event"}:
            scoped.append(group)
            continue
        partitions: dict[str, list[str]] = {}
        for evidence_id in group.evidence_ids:
            source_id = source_by_evidence.get(evidence_id)
            key = source_id or "unassigned"
            partitions.setdefault(key, []).append(evidence_id)
        if len(partitions) == 1:
            scoped.append(group)
            continue
        for source_id, evidence_ids in partitions.items():
            if len(evidence_ids) < 2:
                continue
            suffix = re.sub(r"[^A-Za-z0-9_-]+", "_", source_id).strip("_")
            scoped.append(
                group.model_copy(
                    update={
                        "group_id": f"{group.group_id}_{suffix}",
                        "evidence_ids": evidence_ids,
                        "reason": (
                            f"{group.reason} Scoped to grounded source {source_id!r} "
                            "for nested dependence pooling."
                        ),
                    }
                )
            )
    return scoped


def _normalize_dependence_hierarchy(
    groups: list[TraceDependenceGroup],
) -> list[TraceDependenceGroup]:
    """Close model-proposed lineage groups into a conservative laminar hierarchy.

    Shared membership is transitive within a lineage level, so overlapping groups
    merge. Across levels, a broader factor must contain the whole narrower factor;
    partial overlap expands only the broader group. Deterministic source groups are
    never expanded.
    """

    normalized = [group.model_copy(deep=True) for group in groups]
    seen_ids: dict[str, int] = {}
    for index, group in enumerate(normalized):
        count = seen_ids.get(group.group_id, 0)
        seen_ids[group.group_id] = count + 1
        if count:
            normalized[index] = group.model_copy(
                update={"group_id": f"{group.group_id}_normalized_{count + 1}"}
            )

    level_order = {"claim": 0, "event": 1, "source": 2, "author": 3}
    changed = True
    while changed:
        changed = False
        for left_index, left in enumerate(normalized):
            left_ids = set(left.evidence_ids)
            for right_index in range(left_index + 1, len(normalized)):
                right = normalized[right_index]
                if left.level != right.level or not left_ids & set(right.evidence_ids):
                    continue
                if left.level == "source":
                    raise ValueError(
                        "deterministic source dependence groups overlap unexpectedly: "
                        f"{left.group_id}, {right.group_id}"
                    )
                merged_ids = list(
                    dict.fromkeys([*left.evidence_ids, *right.evidence_ids])
                )
                normalized[left_index] = left.model_copy(
                    update={
                        "evidence_ids": merged_ids,
                        "dependence_strength": max(
                            left.dependence_strength,
                            right.dependence_strength,
                        ),
                        "reason": (
                            f"{left.reason} Deterministic transitive closure merged "
                            f"overlapping {left.level} group {right.group_id}: "
                            f"{right.reason}"
                        ),
                    }
                )
                del normalized[right_index]
                changed = True
                break
            if changed:
                break
        if changed:
            continue

        for left_index, left in enumerate(normalized):
            left_ids = set(left.evidence_ids)
            for right_index, right in enumerate(normalized[left_index + 1 :], start=left_index + 1):
                if left.level == right.level:
                    continue
                right_ids = set(right.evidence_ids)
                if not left_ids & right_ids:
                    continue
                narrower_index, broader_index = (
                    (left_index, right_index)
                    if level_order[left.level] < level_order[right.level]
                    else (right_index, left_index)
                )
                narrower = normalized[narrower_index]
                broader = normalized[broader_index]
                if set(narrower.evidence_ids).issubset(set(broader.evidence_ids)):
                    continue
                if broader.level == "source":
                    raise ValueError(
                        "semantic dependence group crosses an immutable source boundary: "
                        f"{narrower.group_id}, {broader.group_id}"
                    )
                normalized[broader_index] = broader.model_copy(
                    update={
                        "evidence_ids": list(
                            dict.fromkeys(
                                [*broader.evidence_ids, *narrower.evidence_ids]
                            )
                        ),
                        "reason": (
                            f"{broader.reason} Deterministic laminar closure expanded "
                            f"this {broader.level} factor to contain narrower group "
                            f"{narrower.group_id}."
                        ),
                    }
                )
                changed = True
                break
            if changed:
                break
    return normalized


def complete_source_dependence_groups(
    model: TraceDependenceModel,
    extraction: ExtractionResult,
    *,
    excluded_evidence_ids: set[str],
    additional_source_by_evidence: dict[str, str] | None = None,
) -> TraceDependenceModel:
    """Complete and verify source groups from deterministic evidence provenance.

    The LLM may infer claim, narrated-event, and shared-author lineage. It cannot
    decide whether two items carry the same packet source ID. Every multi-item
    source therefore receives one complete source group, with a conservative
    dependence floor, before Bayesian updating.
    """

    additional_source_by_evidence = additional_source_by_evidence or {}
    known_evidence_ids = {
        *(item.id for item in extraction.evidence),
        *additional_source_by_evidence,
    }
    proposed_source_groups = [
        group for group in model.groups if group.level == "source"
    ]
    other_groups = _scope_semantic_groups_to_sources(
        [group for group in model.groups if group.level != "source"],
        extraction,
    )
    by_source: dict[str, list[str]] = {}
    for item in extraction.evidence:
        if item.id in excluded_evidence_ids or not item.source_id:
            continue
        by_source.setdefault(item.source_id, []).append(item.id)
    for evidence_id, source_id in additional_source_by_evidence.items():
        if evidence_id in excluded_evidence_ids or not source_id:
            continue
        by_source.setdefault(source_id, []).append(evidence_id)
    additional_ids_by_source: dict[str, set[str]] = {}
    for evidence_id, source_id in additional_source_by_evidence.items():
        additional_ids_by_source.setdefault(source_id, set()).add(evidence_id)
    expected_sets = {
        source_id: evidence_ids
        for source_id, evidence_ids in by_source.items()
        if len(evidence_ids) >= 2
    }

    completed: list[TraceDependenceGroup] = []
    consumed_group_ids: set[str] = set()
    for source_id, evidence_ids in expected_sets.items():
        expected = set(evidence_ids)
        overlapping = [
            group
            for group in proposed_source_groups
            if expected & set(group.evidence_ids)
        ]
        prior_expected = expected - additional_ids_by_source.get(source_id, set())
        if len(overlapping) > 1 or (
            overlapping
            and set(overlapping[0].evidence_ids) != expected
            and set(overlapping[0].evidence_ids) != prior_expected
        ):
            raise ValueError(
                f"source dependence group for {source_id!r} does not match "
                "deterministic source membership"
            )
        if overlapping:
            proposed = overlapping[0]
            consumed_group_ids.add(proposed.group_id)
            completed.append(
                proposed.model_copy(
                    update={
                        "evidence_ids": evidence_ids,
                        "dependence_strength": max(
                            proposed.dependence_strength,
                            SOURCE_DEPENDENCE_FLOOR,
                        ),
                    }
                )
            )
        else:
            completed.append(
                TraceDependenceGroup(
                    group_id=_source_group_id(source_id),
                    level="source",
                    evidence_ids=evidence_ids,
                    reason=(
                        "Items share one grounded source document and its recording, "
                        "selection, and narrative-production process."
                    ),
                    dependence_strength=SOURCE_DEPENDENCE_FLOOR,
                )
            )

    unused = [
        group.group_id
        for group in proposed_source_groups
        if group.group_id not in consumed_group_ids
    ]
    if unused:
        raise ValueError(
            "source dependence groups lack exact deterministic source membership: "
            f"{sorted(unused)}"
        )
    unknown = {
        evidence_id
        for group in [*other_groups, *completed]
        for evidence_id in group.evidence_ids
        if evidence_id not in known_evidence_ids
    }
    if unknown:
        raise ValueError(
            f"dependence model references unknown evidence: {sorted(unknown)}"
        )
    excluded = {
        evidence_id
        for group in [*other_groups, *completed]
        for evidence_id in group.evidence_ids
        if evidence_id in excluded_evidence_ids
    }
    if excluded:
        raise ValueError(
            f"dependence model includes excluded evidence: {sorted(excluded)}"
        )
    return TraceDependenceModel(
        groups=_normalize_dependence_hierarchy([*other_groups, *completed])
    )


def _exclude_dependence_group_members(
    groups: list[TraceDependenceGroup],
    excluded_evidence_ids: set[str],
) -> list[TraceDependenceGroup]:
    """Apply the no-double-use contract before dependence validation."""

    retained_groups: list[TraceDependenceGroup] = []
    for group in groups:
        retained_ids = [
            evidence_id
            for evidence_id in group.evidence_ids
            if evidence_id not in excluded_evidence_ids
        ]
        if len(retained_ids) >= 2:
            retained_groups.append(
                group.model_copy(update={"evidence_ids": retained_ids})
            )
    return retained_groups


def prediction_classification_issues(
    result: TestingResult,
    hypothesis_space: HypothesisSpace,
) -> list[str]:
    """Return completeness and ownership defects in prediction classifications."""

    expected_prediction_owners = {
        prediction.id: hypothesis.id
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
    }
    classification_keys = [
        (item.hypothesis_id, item.prediction_id)
        for item in result.prediction_classifications
    ]
    if len(classification_keys) != len(set(classification_keys)):
        from collections import Counter

        duplicates = {
            key: count
            for key, count in Counter(classification_keys).items()
            if count > 1
        }
        return [f"duplicate prediction classifications: {duplicates}"]
    actual_prediction_owners = {
        item.prediction_id: item.hypothesis_id
        for item in result.prediction_classifications
    }
    if actual_prediction_owners != expected_prediction_owners:
        missing = set(expected_prediction_owners) - set(actual_prediction_owners)
        extra = set(actual_prediction_owners) - set(expected_prediction_owners)
        misowned = {
            prediction_id: {
                "actual": actual_prediction_owners[prediction_id],
                "expected": expected_prediction_owners[prediction_id],
            }
            for prediction_id in set(actual_prediction_owners)
            & set(expected_prediction_owners)
            if actual_prediction_owners[prediction_id]
            != expected_prediction_owners[prediction_id]
        }
        return [
            "prediction classification coverage mismatch — "
            f"missing {sorted(missing)}, extra {sorted(extra)}, "
            f"misowned {misowned}"
        ]
    return []


def _validate_testing_result(
    result: TestingResult,
    *,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    expected_ev_ids: list[str],
    excluded_evidence_ids: set[str] | None = None,
) -> set[str]:
    """Validate the deterministic matrix and dependence-cluster invariants."""

    classification_issues = prediction_classification_issues(
        result, hypothesis_space
    )
    if classification_issues:
        raise ValueError("testing: " + "; ".join(classification_issues))
    return _validate_likelihood_rows(
        result,
        hypothesis_space=hypothesis_space,
        partition_audit=partition_audit,
        expected_ev_ids=expected_ev_ids,
        excluded_evidence_ids=excluded_evidence_ids,
    )


def _validate_likelihood_rows(
    result: TestingResult,
    *,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    expected_ev_ids: list[str],
    excluded_evidence_ids: set[str] | None = None,
) -> set[str]:
    """Validate one complete set of likelihood rows without lineage metadata."""

    expected_hyp_ids = [hypothesis.id for hypothesis in hypothesis_space.hypotheses]
    expected_hyp_id_set = set(expected_hyp_ids)
    expected_ev_id_set = set(expected_ev_ids)
    seen_ev_ids: list[str] = []
    for item in result.evidence_likelihoods:
        seen_ev_ids.append(item.evidence_id)
        hyp_ids = [hl.hypothesis_id for hl in item.hypothesis_likelihoods]
        if len(hyp_ids) != len(set(hyp_ids)):
            raise ValueError(
                f"testing: duplicate hypothesis ids in vector for evidence '{item.evidence_id}': {hyp_ids}"
            )
        if set(hyp_ids) != expected_hyp_id_set:
            raise ValueError(
                f"testing: evidence '{item.evidence_id}' vector covers {sorted(set(hyp_ids))}, "
                f"expected exactly {sorted(expected_hyp_id_set)}"
            )

    require_prediction_lineage_integrity(
        result,
        hypothesis_space,
        partition_audit,
        excluded_evidence_ids=excluded_evidence_ids,
    )
    if len(seen_ev_ids) != len(set(seen_ev_ids)):
        from collections import Counter

        duplicate_counts = {ev_id: count for ev_id, count in Counter(seen_ev_ids).items() if count > 1}
        raise ValueError(f"testing: duplicate evidence ids in likelihood vectors: {duplicate_counts}")
    if set(seen_ev_ids) != expected_ev_id_set:
        missing = expected_ev_id_set - set(seen_ev_ids)
        extra = set(seen_ev_ids) - expected_ev_id_set
        raise ValueError(
            f"testing: evidence coverage mismatch — missing {sorted(missing)}, extra {sorted(extra)}"
        )

    clustered: set[str] = set()
    for cluster in result.dependence_clusters:
        ids = cluster.evidence_ids
        unknown = set(ids) - expected_ev_id_set
        if unknown:
            raise ValueError(f"testing: dependence cluster references unknown evidence {sorted(unknown)}")
        if len(set(ids)) < 2:
            raise ValueError(f"testing: dependence cluster must have >=2 distinct members, got {ids}")
        overlap = clustered & set(ids)
        if overlap:
            raise ValueError(f"testing: evidence in multiple dependence clusters: {sorted(overlap)}")
        clustered |= set(ids)

    return clustered


def accepted_contrast_prediction_ids(
    partition_audit: PartitionAudit,
    h1_id: str,
    h2_id: str,
) -> set[str]:
    """Return accepted prediction IDs for one unordered rival pair."""

    for pair in partition_audit.rival_pairs:
        if {pair.h1_id, pair.h2_id} != {h1_id, h2_id}:
            continue
        return {
            prediction_id
            for contrast in pair.prediction_contrasts
            for prediction_id in (
                contrast.h1_prediction_id,
                contrast.h2_prediction_id,
            )
        }
    return set()


def aligned_direct_prediction_links(
    item: EvidenceLikelihood,
    partition_audit: PartitionAudit,
    h1_id: str,
    h2_id: str,
    favored_id: str,
) -> list[EvidencePredictionLink]:
    """Return direct accepted-contrast links aligned with a pairwise LR direction."""

    accepted_prediction_ids = accepted_contrast_prediction_ids(
        partition_audit,
        h1_id,
        h2_id,
    )
    return [
        link
        for link in item.prediction_links
        if link.directness == "direct"
        and link.prediction_id in accepted_prediction_ids
        and (
            (link.hypothesis_id == favored_id and link.assessment == "observed")
            or (
                link.hypothesis_id != favored_id
                and link.assessment == "contradicted"
            )
        )
    ]


def prediction_lineage_issues(
    result: TestingResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    *,
    excluded_evidence_ids: set[str] | None = None,
) -> list[str]:
    """Return malformed prediction-link lineage in one test matrix.

    Prediction links are provenance, not a numerical eligibility license. Semantic
    discrimination is decided later by the mode-scoped independent audit.
    """

    del partition_audit, excluded_evidence_ids
    prediction_owner = {
        prediction.id: hypothesis.id
        for hypothesis in hypothesis_space.hypotheses
        for prediction in hypothesis.observable_predictions
    }
    issues: list[str] = []
    for item in result.evidence_likelihoods:
        duplicate_links: set[tuple[str, str, str, str]] = set()
        seen_links: set[tuple[str, str, str, str]] = set()
        for link in item.prediction_links:
            key = (
                link.hypothesis_id,
                link.prediction_id,
                link.assessment,
                link.directness,
            )
            if key in seen_links:
                duplicate_links.add(key)
            seen_links.add(key)
            owner = prediction_owner.get(link.prediction_id)
            if owner is None:
                issues.append(
                    f"{item.evidence_id} links unknown prediction {link.prediction_id}"
                )
            elif owner != link.hypothesis_id:
                issues.append(
                    f"{item.evidence_id} links prediction {link.prediction_id} to "
                    f"{link.hypothesis_id}, but it is owned by {owner}"
                )
        if duplicate_links:
            issues.append(
                f"{item.evidence_id} contains duplicate prediction links: "
                f"{sorted(duplicate_links)}"
            )

    return issues


def require_prediction_lineage_integrity(
    result: TestingResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    *,
    excluded_evidence_ids: set[str] | None = None,
) -> TestingResult:
    """Fail when supplied prediction provenance is malformed."""

    issues = prediction_lineage_issues(
        result,
        hypothesis_space,
        partition_audit,
        excluded_evidence_ids=excluded_evidence_ids,
    )
    if issues:
        raise ValueError("testing prediction lineage invalid: " + "; ".join(issues))
    return result


def _repair_prompt(base_prompt: str, validation_error: str) -> str:
    """Append deterministic validation feedback for a complete Pass 3 retry."""

    return (
        f"{base_prompt}\n\n"
        "## Validation repair required\n\n"
        "Your previous response was valid JSON but failed deterministic "
        "process-tracing validation:\n\n"
        f"{validation_error}\n\n"
        "Return a COMPLETE corrected result for all evidence items. Do not omit "
        "any evidence likelihood vector. Dependence clusters must use only exact "
        "evidence ids from the input, each cluster must contain at least two "
        "distinct ids, and no evidence id may appear in more than one cluster. "
        "If an item could fit multiple overlapping clusters, choose the single "
        "most specific cluster for that item and leave it out of the others. Return exactly one "
        "prediction classification for every observable prediction under its owning "
        "hypothesis."
    )


def _build_evidence_exclusion_plan(
    hypothesis_space: HypothesisSpace,
    prior_evidence_ids: list[str],
    post_selection_evidence_ids: list[str] | None = None,
    retained_generation_evidence_ids: set[str] | None = None,
    post_selection_reason: EvidenceExclusionReason = "post_selection_refinement",
) -> dict[str, _EvidenceExclusionPlanItem]:
    """Return deterministic reasons for retained evidence that cannot test."""
    plan: dict[str, _EvidenceExclusionPlanItem] = {}
    for hypothesis in hypothesis_space.hypotheses:
        for evidence_id in hypothesis.generation_evidence_ids:
            if (
                retained_generation_evidence_ids is not None
                and evidence_id not in retained_generation_evidence_ids
            ):
                continue
            entry = plan.setdefault(
                evidence_id,
                {"reasons": [], "related_hypothesis_ids": []},
            )
            if "hypothesis_generation" not in entry["reasons"]:
                entry["reasons"].append("hypothesis_generation")
            if hypothesis.id not in entry["related_hypothesis_ids"]:
                entry["related_hypothesis_ids"].append(hypothesis.id)
    for evidence_id in prior_evidence_ids:
        entry = plan.setdefault(
            evidence_id,
            {"reasons": [], "related_hypothesis_ids": []},
        )
        if "prior_input" not in entry["reasons"]:
            entry["reasons"].append("prior_input")
    for evidence_id in post_selection_evidence_ids or []:
        entry = plan.setdefault(
            evidence_id,
            {"reasons": [], "related_hypothesis_ids": []},
        )
        if post_selection_reason not in entry["reasons"]:
            entry["reasons"].append(post_selection_reason)
    return plan


def _apply_evidence_exclusions(
    result: TestingResult,
    hypothesis_space: HypothesisSpace,
    prior_evidence_ids: list[str],
    post_selection_evidence_ids: list[str] | None = None,
    post_selection_reason: EvidenceExclusionReason = "post_selection_refinement",
) -> TestingResult:
    """Neutralize declared formulation/prior evidence while preserving it visibly."""
    plan = _build_evidence_exclusion_plan(
        hypothesis_space,
        prior_evidence_ids,
        post_selection_evidence_ids,
        retained_generation_evidence_ids={
            item.evidence_id
            for item in result.evidence_likelihoods
        },
        post_selection_reason=post_selection_reason,
    )
    if not plan:
        result.evidence_exclusions = []
        return result

    result_evidence_ids = {item.evidence_id for item in result.evidence_likelihoods}
    unknown = set(plan) - result_evidence_ids
    if unknown:
        raise ValueError(
            f"evidence exclusions reference unknown testing evidence ids: {sorted(unknown)}"
        )

    hypothesis_ids = [hypothesis.id for hypothesis in hypothesis_space.hypotheses]
    exclusions: list[EvidenceExclusion] = []
    for item in result.evidence_likelihoods:
        details = plan.get(item.evidence_id)
        if details is None:
            continue
        item.hypothesis_likelihoods = [
            HypothesisLikelihood(
                hypothesis_id=hypothesis_id,
                relative_likelihood=1.0,
                diagnostic_type="straw_in_the_wind",
            )
            for hypothesis_id in hypothesis_ids
        ]
        item.relevance = 0.0
        item.justification = (
            "Excluded from likelihood updating because this corpus item informed "
            + " and ".join(reason.replace("_", " ") for reason in details["reasons"])
            + "; retained for provenance and audit only."
        )
        exclusions.append(
            EvidenceExclusion(
                evidence_id=item.evidence_id,
                reasons=details["reasons"],
                related_hypothesis_ids=details["related_hypothesis_ids"],
                explanation=item.justification,
            )
        )

    excluded_ids = set(plan)
    retained_clusters = []
    for cluster in result.dependence_clusters:
        retained_ids = [
            evidence_id
            for evidence_id in cluster.evidence_ids
            if evidence_id not in excluded_ids
        ]
        if len(retained_ids) >= 2:
            retained_clusters.append(cluster.model_copy(update={"evidence_ids": retained_ids}))
    result.dependence_clusters = retained_clusters
    if result.dependence_model is not None:
        result.dependence_model = TraceDependenceModel(
            groups=_exclude_dependence_group_members(
                result.dependence_model.groups,
                excluded_ids,
            )
        )
    result.evidence_exclusions = exclusions
    return result


def require_evidence_exclusion_integrity(
    result: TestingResult,
    hypothesis_space: HypothesisSpace,
    prior_evidence_ids: list[str],
    post_selection_evidence_ids: list[str] | None = None,
    retained_generation_evidence_ids: set[str] | None = None,
    post_selection_reason: EvidenceExclusionReason | None = None,
) -> TestingResult:
    """Reject cached or edited testing artifacts that violate the no-double-use contract."""
    resolved_post_selection_reason: EvidenceExclusionReason
    if post_selection_reason is None:
        observed_post_selection_reasons = {
            reason
            for exclusion in result.evidence_exclusions
            if exclusion.evidence_id in set(post_selection_evidence_ids or [])
            for reason in exclusion.reasons
            if reason in {"post_selection_refinement", "same_case_theory_reuse"}
        }
        if len(observed_post_selection_reasons) > 1:
            raise ValueError(
                "testing mixes incompatible post-selection evidence exclusion reasons"
            )
        resolved_post_selection_reason = (
            next(iter(observed_post_selection_reasons))
            if observed_post_selection_reasons
            else "post_selection_refinement"
        )
    else:
        resolved_post_selection_reason = post_selection_reason
    plan = _build_evidence_exclusion_plan(
        hypothesis_space,
        prior_evidence_ids,
        post_selection_evidence_ids,
        retained_generation_evidence_ids,
        resolved_post_selection_reason,
    )
    actual_exclusions = {item.evidence_id: item for item in result.evidence_exclusions}
    if len(actual_exclusions) != len(result.evidence_exclusions):
        raise ValueError("testing contains duplicate evidence exclusion records")
    if set(actual_exclusions) != set(plan):
        raise ValueError(
            "testing evidence exclusion coverage mismatch: "
            f"missing {sorted(set(plan) - set(actual_exclusions))}, "
            f"extra {sorted(set(actual_exclusions) - set(plan))}"
        )

    likelihoods = {item.evidence_id: item for item in result.evidence_likelihoods}
    expected_hypothesis_ids = {item.id for item in hypothesis_space.hypotheses}
    for evidence_id, expected in plan.items():
        exclusion = actual_exclusions[evidence_id]
        if exclusion.reasons != expected["reasons"]:
            raise ValueError(f"testing exclusion reasons mismatch for '{evidence_id}'")
        if exclusion.related_hypothesis_ids != expected["related_hypothesis_ids"]:
            raise ValueError(
                f"testing exclusion hypothesis provenance mismatch for '{evidence_id}'"
            )
        likelihood = likelihoods.get(evidence_id)
        if likelihood is None:
            raise ValueError(f"testing exclusion '{evidence_id}' has no likelihood vector")
        cells = likelihood.hypothesis_likelihoods
        if (
            likelihood.relevance != 0.0
            or {cell.hypothesis_id for cell in cells} != expected_hypothesis_ids
            or any(cell.relative_likelihood != 1.0 for cell in cells)
        ):
            raise ValueError(
                f"testing exclusion '{evidence_id}' is not a neutral complete vector"
            )
    clustered_exclusions = {
        evidence_id
        for cluster in result.dependence_clusters
        for evidence_id in cluster.evidence_ids
        if evidence_id in plan
    }
    if result.dependence_model is not None:
        clustered_exclusions.update(
            evidence_id
            for group in result.dependence_model.groups
            for evidence_id in group.evidence_ids
            if evidence_id in plan
        )
    if clustered_exclusions:
        raise ValueError(
            "excluded evidence remains in dependence structures: "
            f"{sorted(clustered_exclusions)}"
        )
    return result


def _matrix_repair_prompt(base_prompt: str, validation_error: str) -> str:
    """Request a complete correction for one bounded matrix batch."""

    return (
        f"{base_prompt}\n\n"
        "## Matrix-batch validation repair required\n\n"
        "Your previous response failed deterministic validation:\n\n"
        f"{validation_error}\n\n"
        "Return every assigned evidence row exactly once, with exactly one likelihood "
        "for every hypothesis. Preserve exact IDs and any valid prediction provenance."
    )


def _lineage_repair_prompt(base_prompt: str, validation_error: str) -> str:
    """Request a complete correction for the corpus-wide lineage inventory."""

    return (
        f"{base_prompt}\n\n"
        "## Lineage validation repair required\n\n"
        "Your previous response failed deterministic validation:\n\n"
        f"{validation_error}\n\n"
        "Return a complete corrected prediction classification and dependence-group "
        "inventory. Use exact IDs; omit excluded evidence; keep groups disjoint within "
        "each level and nested across claim, event, source, and author levels. Do not "
        "emit source groups because deterministic code supplies them."
    )


def _matrix_corpus_index(
    evidence_json: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return corpus composition without repeating row-level evidence prose."""

    return [
        {
            "id": item["id"],
            "source_id": item["source_id"],
            "source_group": item["source_group"],
            "source_genre": item["source_genre"],
            "evidence_type": item["evidence_type"],
            "approximate_date": item["approximate_date"],
        }
        for item in evidence_json
    ]


def _matrix_batch_exclusions(
    exclusion_plan: dict[str, _EvidenceExclusionPlanItem],
    batch_ids: list[str],
) -> dict[str, _EvidenceExclusionPlanItem]:
    """Project the complete exclusion plan onto rows assigned to this batch."""

    return {
        evidence_id: exclusion_plan[evidence_id]
        for evidence_id in batch_ids
        if evidence_id in exclusion_plan
    }


def _run_chunked_test(
    *,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    brief_hypotheses: list[dict[str, Any]],
    evidence_json: list[dict[str, Any]],
    exclusion_plan: dict[str, _EvidenceExclusionPlanItem],
    model: str | None,
    trace_id: str,
    critic_context: str | None,
    discriminator_audit_context: str | None,
    source_scope_context: str | None,
) -> TestingResult:
    """Elicit a large matrix in bounded batches, then compose one typed result.

    Every row still compares all hypotheses simultaneously. Each batch also sees a
    compact corpus-wide evidence index, while one separate call infers prediction
    classifications and trace-production lineage across the full corpus.
    """

    hypotheses = hypothesis_space.hypotheses
    hypothesis_ids = [hypothesis.id for hypothesis in hypotheses]
    prediction_ids = [
        prediction.id
        for hypothesis in hypotheses
        for prediction in hypothesis.observable_predictions
    ]
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    corpus_index = _matrix_corpus_index(evidence_json)
    contrasts_json = json.dumps(
        [pair.model_dump() for pair in partition_audit.rival_pairs],
        indent=2,
    )
    all_rows: list[EvidenceLikelihood] = []
    batch_size = _matrix_batch_size(len(hypotheses))
    batches = [
        evidence_json[index : index + batch_size]
        for index in range(0, len(evidence_json), batch_size)
    ]
    print(
        f"  Pass 3 scale boundary: {len(evidence_json)} evidence items -> "
        f"{len(batches)} matrix batches of <= {batch_size} rows / "
        f"{TEST_MATRIX_MAX_CELLS} cells plus one lineage call"
    )
    for batch_number, batch in enumerate(batches, start=1):
        batch_ids = [str(item["id"]) for item in batch]
        batch_exclusion_plan = _matrix_batch_exclusions(exclusion_plan, batch_ids)
        messages = render_prompt(
            PROMPTS_DIR / "pass3_test_matrix_chunk.yaml",
            research_question=hypothesis_space.research_question,
            hypotheses_json=json.dumps(brief_hypotheses, indent=2),
            hypothesis_ids=json.dumps(hypothesis_ids),
            prediction_contrasts_json=contrasts_json,
            evidence_exclusions_json=json.dumps(batch_exclusion_plan, indent=2),
            corpus_evidence_index_json=json.dumps(corpus_index, indent=2),
            evidence_json=json.dumps(batch, indent=2),
            batch_number=batch_number,
            batch_count=len(batches),
            critic_context=critic_context or "",
            discriminator_audit_context=discriminator_audit_context or "",
        )
        base_prompt = messages[0]["content"]
        prompt = base_prompt
        response_model = _testing_response_model(
            evidence_ids=batch_ids,
            hypothesis_ids=hypothesis_ids,
            prediction_ids=prediction_ids,
            output="matrix",
        )
        for attempt in range(MAX_VALIDATION_REPAIRS + 1):
            raw_result = call_llm(
                prompt,
                response_model,
                task="process_tracing.test.matrix",
                trace_id=(
                    f"{trace_id}-matrix{batch_number:02d}"
                    if attempt == 0
                    else f"{trace_id}-matrix{batch_number:02d}-repair{attempt}"
                ),
                **kwargs,
            )
            try:
                batch_result = TestingResult.model_validate(raw_result.model_dump())
                _validate_likelihood_rows(
                    batch_result,
                    hypothesis_space=hypothesis_space,
                    partition_audit=partition_audit,
                    expected_ev_ids=batch_ids,
                    excluded_evidence_ids=set(exclusion_plan),
                )
                all_rows.extend(batch_result.evidence_likelihoods)
                break
            except ValueError as exc:
                if attempt >= MAX_VALIDATION_REPAIRS:
                    raise
                print(
                    "  Pass 3 matrix validation repair "
                    f"{batch_number}.{attempt + 1}/{MAX_VALIDATION_REPAIRS}: {exc}"
                )
                prompt = _matrix_repair_prompt(base_prompt, str(exc))

    lineage_messages = render_prompt(
        PROMPTS_DIR / "pass3_test_lineage.yaml",
        research_question=hypothesis_space.research_question,
        hypotheses_json=json.dumps(brief_hypotheses, indent=2),
        evidence_index_json=json.dumps(corpus_index, indent=2),
        evidence_exclusions_json=json.dumps(exclusion_plan, indent=2),
        source_scope_context=source_scope_context or "No source-scope metadata supplied.",
    )
    lineage_base_prompt = lineage_messages[0]["content"]
    lineage_prompt = lineage_base_prompt
    lineage_response_model = _testing_response_model(
        evidence_ids=[str(item["id"]) for item in evidence_json],
        hypothesis_ids=hypothesis_ids,
        prediction_ids=prediction_ids,
        output="lineage",
    )
    for attempt in range(MAX_VALIDATION_REPAIRS + 1):
        raw_lineage = call_llm(
            lineage_prompt,
            lineage_response_model,
            task="process_tracing.test.lineage",
            trace_id=(
                f"{trace_id}-lineage"
                if attempt == 0
                else f"{trace_id}-lineage-repair{attempt}"
            ),
            **kwargs,
        )
        try:
            lineage_payload = raw_lineage.model_dump()
            proposed_groups = [
                TraceDependenceGroup.model_validate(group)
                for group in lineage_payload["dependence_groups"]
            ]
            proposed_groups = _exclude_dependence_group_members(
                proposed_groups,
                set(exclusion_plan),
            )
            dependence_model = complete_source_dependence_groups(
                TraceDependenceModel.model_construct(groups=proposed_groups),
                extraction,
                excluded_evidence_ids=set(exclusion_plan),
            )
            result = TestingResult(
                evidence_likelihoods=all_rows,
                dependence_model=dependence_model,
                prediction_classifications=lineage_payload[
                    "prediction_classifications"
                ],
            )
            _validate_testing_result(
                result,
                hypothesis_space=hypothesis_space,
                partition_audit=partition_audit,
                expected_ev_ids=[str(item["id"]) for item in evidence_json],
                excluded_evidence_ids=set(exclusion_plan),
            )
            return result
        except ValueError as exc:
            if attempt >= MAX_VALIDATION_REPAIRS:
                raise
            print(
                f"  Pass 3 lineage validation repair {attempt + 1}/"
                f"{MAX_VALIDATION_REPAIRS}: {exc}"
            )
            lineage_prompt = _lineage_repair_prompt(lineage_base_prompt, str(exc))

    raise RuntimeError("chunked testing validation failed without raising")


def run_test(
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    *,
    model: str | None = None,
    trace_id: str | None = None,
    critic_context: str | None = None,
    discriminator_audit_context: str | None = None,
    prior_evidence_ids: list[str] | None = None,
    post_selection_evidence_ids: list[str] | None = None,
    post_selection_reason: EvidenceExclusionReason = "post_selection_refinement",
    source_scope_context: str | None = None,
) -> TestingResult:
    """Elicit coherent evidence×hypothesis vectors with bounded scale handling.

    critic_context: optional summary from Pass 3.7 structural critic to inject
    into the prompt when re-eliciting after a critic review.
    discriminator_audit_context: exact rejected quote-level judgments from the
    independent semantic audit. These govern bounded re-elicitation.
    """
    trace_id = default_trace_id(trace_id)

    hyps = hypothesis_space.hypotheses
    evidence = extraction.evidence
    prior_evidence_ids = prior_evidence_ids or []
    exclusion_plan = _build_evidence_exclusion_plan(
        hypothesis_space,
        prior_evidence_ids,
        post_selection_evidence_ids,
        post_selection_reason=post_selection_reason,
    )

    brief_hypotheses = [
        {
            "id": h.id,
            "description": h.description,
            "causal_mechanism": h.causal_mechanism,
            "observable_predictions": [
                prediction.model_dump() for prediction in h.observable_predictions
            ],
        }
        for h in hyps
    ]
    evidence_json = [
        {
            "id": e.id,
            "description": e.description,
            "source_text": e.source_quote or e.source_text[:500],
            "source_id": e.source_id,
            "source_group": e.source_group,
            "source_genre": e.source_genre,
            "evidence_type": e.evidence_type,
            "approximate_date": e.approximate_date,
        }
        for e in evidence
    ]

    if len(evidence_json) > _matrix_batch_size(len(hyps)):
        result = _run_chunked_test(
            extraction=extraction,
            hypothesis_space=hypothesis_space,
            partition_audit=partition_audit,
            brief_hypotheses=brief_hypotheses,
            evidence_json=evidence_json,
            exclusion_plan=exclusion_plan,
            model=model,
            trace_id=trace_id,
            critic_context=critic_context,
            discriminator_audit_context=discriminator_audit_context,
            source_scope_context=source_scope_context,
        )
    else:
        result = _run_single_test(
            extraction=extraction,
            hypothesis_space=hypothesis_space,
            partition_audit=partition_audit,
            brief_hypotheses=brief_hypotheses,
            evidence_json=evidence_json,
            exclusion_plan=exclusion_plan,
            model=model,
            trace_id=trace_id,
            critic_context=critic_context,
            discriminator_audit_context=discriminator_audit_context,
            source_scope_context=source_scope_context,
        )

    result = _apply_evidence_exclusions(
        result,
        hypothesis_space,
        prior_evidence_ids,
        post_selection_evidence_ids,
        post_selection_reason,
    )
    require_evidence_exclusion_integrity(
        result,
        hypothesis_space,
        prior_evidence_ids,
        post_selection_evidence_ids,
        {item.id for item in extraction.evidence},
        post_selection_reason,
    )
    require_prediction_lineage_integrity(
        result,
        hypothesis_space,
        partition_audit,
        excluded_evidence_ids=set(exclusion_plan),
    )
    clustered = {
        evidence_id
        for cluster in result.dependence_clusters
        for evidence_id in cluster.evidence_ids
    }
    if result.dependence_model is not None:
        clustered = {
            evidence_id
            for group in result.dependence_model.groups
            for evidence_id in group.evidence_ids
        }
    n_clusters = len(result.dependence_clusters)
    if result.dependence_model is not None:
        n_clusters = len(result.dependence_model.groups)
    n_excluded = len(result.evidence_exclusions)
    print(f"  {len(result.evidence_likelihoods)}/{len(evidence)} evidence items vectorized across {len(hyps)} hypotheses"
          f" ({n_clusters} dependence groups covering {len(clustered)} items; "
          f"{n_excluded} excluded from updating)")
    return result


def _run_single_test(
    *,
    extraction: ExtractionResult,
    hypothesis_space: HypothesisSpace,
    partition_audit: PartitionAudit,
    brief_hypotheses: list[dict[str, Any]],
    evidence_json: list[dict[str, Any]],
    exclusion_plan: dict[str, _EvidenceExclusionPlanItem],
    model: str | None,
    trace_id: str,
    critic_context: str | None,
    discriminator_audit_context: str | None,
    source_scope_context: str | None,
) -> TestingResult:
    """Preserve one-call elicitation for matrices inside the tested scale bound."""

    hyps = hypothesis_space.hypotheses
    evidence = extraction.evidence

    messages = render_prompt(
        PROMPTS_DIR / "pass3_test.yaml",
        research_question=hypothesis_space.research_question,
        hypotheses_json=json.dumps(brief_hypotheses, indent=2),
        evidence_json=json.dumps(evidence_json, indent=2),
        hypothesis_ids=json.dumps([h.id for h in hyps]),
        evidence_exclusions_json=json.dumps(exclusion_plan, indent=2),
        prediction_contrasts_json=json.dumps(
            [pair.model_dump() for pair in partition_audit.rival_pairs],
            indent=2,
        ),
        critic_context=critic_context or "",
        discriminator_audit_context=discriminator_audit_context or "",
        source_scope_context=source_scope_context or "No source-scope metadata supplied.",
    )
    expected_hyp_ids = [h.id for h in hyps]
    expected_ev_ids = [e.id for e in evidence]
    response_model = _testing_response_model(
        evidence_ids=expected_ev_ids,
        hypothesis_ids=expected_hyp_ids,
        prediction_ids=[
            prediction.id
            for hypothesis in hyps
            for prediction in hypothesis.observable_predictions
        ],
    )
    kwargs: dict[str, Any] = optional_model_kwargs(model)
    base_prompt = messages[0]["content"]
    prompt = base_prompt
    last_error: ValueError | None = None
    for attempt in range(MAX_VALIDATION_REPAIRS + 1):
        raw_result = call_llm(
            prompt,
            response_model,
            task="process_tracing.test",
            trace_id=trace_id if attempt == 0 else f"{trace_id}-repair{attempt}",
            **kwargs,
        )
        try:
            raw_payload = raw_result.model_dump()
            dependence_groups = raw_payload.pop("dependence_groups", None)
            if dependence_groups is not None:
                # Fresh producers use the hierarchy. Flat clusters remain only as a
                # compatibility path for existing artifacts and test fixtures.
                raw_payload["dependence_clusters"] = []
            result = TestingResult.model_validate(raw_payload)
            if dependence_groups is not None:
                proposed_groups = [
                    TraceDependenceGroup.model_validate(group)
                    for group in dependence_groups
                ]
                proposed_groups = _exclude_dependence_group_members(
                    proposed_groups,
                    set(exclusion_plan),
                )
                result.dependence_model = complete_source_dependence_groups(
                    TraceDependenceModel.model_construct(groups=proposed_groups),
                    extraction,
                    excluded_evidence_ids=set(exclusion_plan),
                )
            clustered = _validate_testing_result(
                result,
                hypothesis_space=hypothesis_space,
                partition_audit=partition_audit,
                expected_ev_ids=expected_ev_ids,
                excluded_evidence_ids=set(exclusion_plan),
            )
            break
        except ValueError as exc:
            last_error = exc
            if attempt >= MAX_VALIDATION_REPAIRS:
                raise
            print(f"  Pass 3 validation repair {attempt + 1}/{MAX_VALIDATION_REPAIRS}: {exc}")
            prompt = _repair_prompt(base_prompt, str(exc))
    else:  # pragma: no cover - loop exits by break or raise
        raise RuntimeError(f"testing validation failed without raising: {last_error}")

    return result
