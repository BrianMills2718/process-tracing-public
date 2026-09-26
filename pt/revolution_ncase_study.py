"""Versioned N-case study adoption over immutable case-local artifacts.

This module extends the accepted two-case revolution vertical without mutating
its v1 contracts.  The N-case artifact owns membership, source-development
state, focused comparison blocks, and exact lineage.  Individual CaseTrace
artifacts remain case-local and comparisons remain block-local.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, Field, model_serializer, model_validator

from pt.revolution_case_trace import sha256_json
from pt.revolution_ncase_selection import (
    AcceptedTenCaseSelectedSet,
    SelectionSlotId,
    artifact_sha256,
)
from pt.revolution_selection import load_case_inventory
from pt.schemas_study import CaseTrace, RevolutionCaseTraceManifest, StrictStudyModel


_SHA256_PATTERN = r"^[0-9a-f]{64}$"
FRANCE_CASE_ID = "case_829e1f5a806ecf64cd5d"
HUNGARY_CASE_ID = "case_df5e5dd293f3bf14155c"
FEBRUARY_1917_CASE_ID = "case_6102c81eae146d4f1bf2"
RUSSIA_1905_CASE_ID = "case_79dc55f30d6425331536"


class NCaseStudyContractError(ValueError):
    """Raised when accepted selection or inherited trace lineage drifts."""


class NCaseArtifactBinding(StrictStudyModel):
    data_uri: str = Field(pattern=r"^data://")
    file_sha256: str = Field(pattern=_SHA256_PATTERN)
    semantic_sha256: str | None = Field(default=None, pattern=_SHA256_PATTERN)


class InheritedCaseTraceBinding(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    artifact: NCaseArtifactBinding
    inherited_selected_set_sha256: str = Field(pattern=_SHA256_PATTERN)
    lineage_note: str = Field(min_length=1)


class CompletedCohortCaseTraceBinding(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    artifact: NCaseArtifactBinding


class CompletedSourceCohortTraceBinding(StrictStudyModel):
    cohort_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    trace_manifest: NCaseArtifactBinding
    case_traces: list[CompletedCohortCaseTraceBinding] = Field(
        min_length=2, max_length=4
    )

    @model_validator(mode="after")
    def _unique_cases(self) -> CompletedSourceCohortTraceBinding:
        case_ids = [item.case_id for item in self.case_traces]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("completed cohort repeats case identity")
        return self


class NCaseSourceCohortSpecification(StrictStudyModel):
    cohort_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    execution_order: int = Field(ge=1)
    case_ids: list[str] = Field(min_length=2, max_length=4)
    rationale: str = Field(min_length=1)
    shared_questions: list[str] = Field(min_length=2)
    case_questions: dict[str, list[str]]
    required_source_roles: list[
        Literal[
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        ]
    ] = Field(min_length=4, max_length=4)
    stopping_rule: str = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_cohort(self) -> NCaseSourceCohortSpecification:
        if len(self.case_ids) != len(set(self.case_ids)):
            raise ValueError("source cohort case IDs must be unique")
        if set(self.case_questions) != set(self.case_ids):
            raise ValueError("case questions must cover the cohort exactly")
        if any(not questions for questions in self.case_questions.values()):
            raise ValueError("every cohort case requires a case question")
        if set(self.required_source_roles) != {
            "incumbent_official",
            "challenger_participant",
            "external_observer",
            "scholarly_historiography",
        }:
            raise ValueError("source cohort must retain all four analytical roles")
        return self


class NCaseStudyAdoptionSpecification(StrictStudyModel):
    schema_version: Literal["revolution-ncase-study-adoption-specification/v2"]
    study_id: str = Field(min_length=1)
    frozen_at: AwareDatetime
    accepted_selection: NCaseArtifactBinding
    case_inventory: NCaseArtifactBinding
    inherited_trace_manifest: NCaseArtifactBinding
    inherited_case_traces: list[InheritedCaseTraceBinding] = Field(
        min_length=2, max_length=2
    )
    stable_anchor_case_ids: list[str] = Field(min_length=2, max_length=2)
    source_cohorts: list[NCaseSourceCohortSpecification] = Field(min_length=1)
    completed_cohort_traces: list[CompletedSourceCohortTraceBinding] = Field(
        default_factory=list
    )
    numerical_inference_status: Literal["experimental_post_mvp_calibration"]
    non_claims: list[str] = Field(min_length=4)

    @model_validator(mode="after")
    def _coherent_specification(self) -> NCaseStudyAdoptionSpecification:
        anchor_ids = [item.case_id for item in self.inherited_case_traces]
        if set(anchor_ids) != set(self.stable_anchor_case_ids):
            raise ValueError("inherited traces must cover both stable anchors")
        cohort_ids = [item.cohort_id for item in self.source_cohorts]
        cohort_orders = [item.execution_order for item in self.source_cohorts]
        cohort_case_ids = [
            case_id for cohort in self.source_cohorts for case_id in cohort.case_ids
        ]
        if len(cohort_ids) != len(set(cohort_ids)):
            raise ValueError("source cohort IDs must be unique")
        if len(cohort_orders) != len(set(cohort_orders)):
            raise ValueError("source cohort execution orders must be unique")
        if len(cohort_case_ids) != len(set(cohort_case_ids)):
            raise ValueError("a case cannot belong to multiple source cohorts")
        cohorts_by_id = {item.cohort_id: item for item in self.source_cohorts}
        completed_ids = [item.cohort_id for item in self.completed_cohort_traces]
        if len(completed_ids) != len(set(completed_ids)):
            raise ValueError("completed source cohort IDs must be unique")
        for completed in self.completed_cohort_traces:
            cohort = cohorts_by_id.get(completed.cohort_id)
            if cohort is None:
                raise ValueError("completed trace references an unknown source cohort")
            if {item.case_id for item in completed.case_traces} != set(cohort.case_ids):
                raise ValueError("completed trace must cover its source cohort exactly")
        return self


class NCaseStudyCohortAdoptionSpecification(StrictStudyModel):
    """Append one ordered source cohort without recompiling accepted traces."""

    schema_version: Literal[
        "revolution-ncase-study-cohort-adoption-specification/v2"
    ]
    study_id: str = Field(min_length=1)
    frozen_at: AwareDatetime
    base_study: NCaseArtifactBinding
    accepted_selection_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_cohort: NCaseSourceCohortSpecification
    dependence_treatment: Literal["same_polity_dependent_sequence"]
    non_claims: list[str] = Field(min_length=3)

    @model_validator(mode="after")
    def _coherent_successor(self) -> NCaseStudyCohortAdoptionSpecification:
        if self.source_cohort.execution_order < 2:
            raise ValueError("successor source cohort must follow the first cohort")
        return self


class NCaseStudyCase(StrictStudyModel):
    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    temporal_start: str = Field(min_length=1)
    temporal_end: str = Field(min_length=1)
    provisional_outcome: Literal[
        "revolutionary_transformation", "non_transformation"
    ]
    slot_ids: list[SelectionSlotId] = Field(min_length=1)
    selection_rationale: str = Field(min_length=1)
    verification_needs: list[str] = Field(min_length=1)
    development_status: Literal[
        "inherited_source_limited_trace",
        "source_limited_trace",
        "source_cohort_frozen",
        "selected_pending",
    ]
    source_cohort_id: str | None = None
    inherited_trace: NCaseArtifactBinding | None = None
    developed_trace: NCaseArtifactBinding | None = None

    @model_validator(mode="after")
    def _coherent_development_state(self) -> NCaseStudyCase:
        if self.development_status == "inherited_source_limited_trace":
            if (
                self.inherited_trace is None
                or self.source_cohort_id is not None
                or self.developed_trace is not None
            ):
                raise ValueError("inherited trace state requires only a trace binding")
        elif self.development_status == "source_limited_trace":
            if (
                self.source_cohort_id is None
                or self.developed_trace is None
                or self.inherited_trace is not None
            ):
                raise ValueError("developed trace state requires cohort and trace binding")
        elif self.development_status == "source_cohort_frozen":
            if (
                self.source_cohort_id is None
                or self.inherited_trace is not None
                or self.developed_trace is not None
            ):
                raise ValueError("cohort state requires only a source cohort ID")
        elif (
            self.source_cohort_id is not None
            or self.inherited_trace is not None
            or self.developed_trace is not None
        ):
            raise ValueError("pending case cannot claim cohort or trace artifacts")
        return self


class NCaseFocusedComparisonBlock(StrictStudyModel):
    block_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    question: str = Field(min_length=1)
    case_ids: list[str] = Field(min_length=2, max_length=5)
    rationale: str = Field(min_length=1)
    dependence_risks: list[str] = Field(min_length=1)
    readiness: Literal[
        "anchor_inspectable",
        "trace_inspectable",
        "partially_source_developed",
        "selected_only",
    ]


class NCaseDependenceRelationship(StrictStudyModel):
    left_case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    right_case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    relationship: str = Field(min_length=1)
    implication: str = Field(min_length=1)


class RevolutionNCaseStudy(StrictStudyModel):
    schema_version: Literal["revolution-ncase-study/v1"]
    study_id: str = Field(min_length=1)
    accepted_selection: NCaseArtifactBinding
    case_inventory: NCaseArtifactBinding
    inherited_trace_manifest: NCaseArtifactBinding
    completed_trace_manifests: list[NCaseArtifactBinding] = Field(
        default_factory=list
    )
    stable_anchor_case_ids: list[str] = Field(min_length=2, max_length=2)
    cases: list[NCaseStudyCase] = Field(min_length=10, max_length=10)
    source_cohorts: list[NCaseSourceCohortSpecification] = Field(min_length=1)
    comparison_blocks: list[NCaseFocusedComparisonBlock] = Field(min_length=3)
    dependence_relationships: list[NCaseDependenceRelationship] = Field(min_length=1)
    numerical_inference_status: Literal["experimental_post_mvp_calibration"]
    next_action: Literal[
        "develop_france_hungary_source_cohort",
        "develop_next_source_cohort",
        "run_bounded_cross_case_comparison",
    ]
    non_claims: list[str] = Field(min_length=4)
    lifecycle: Literal["source_development", "case_tracing_complete"]
    compiled_at: AwareDatetime
    compiler_revision: str = Field(pattern=r"^[0-9a-f]{40}$")

    @model_validator(mode="after")
    def _coherent_ncase_study(self) -> RevolutionNCaseStudy:
        case_ids = [item.case_id for item in self.cases]
        refs = [item.selection_ref for item in self.cases]
        if len(case_ids) != len(set(case_ids)) or len(refs) != len(set(refs)):
            raise ValueError("N-case study repeats case identity")
        if not set(self.stable_anchor_case_ids) <= set(case_ids):
            raise ValueError("N-case study drops a stable anchor")
        cohort_ids = {item.cohort_id for item in self.source_cohorts}
        if any(
            item.source_cohort_id not in cohort_ids
            for item in self.cases
            if item.source_cohort_id is not None
        ):
            raise ValueError("case references an unknown source cohort")
        block_case_ids = {case_id for item in self.comparison_blocks for case_id in item.case_ids}
        if block_case_ids != set(case_ids):
            raise ValueError("focused blocks must cover all and only selected cases")
        if any(
            {item.left_case_id, item.right_case_id} - set(case_ids)
            for item in self.dependence_relationships
        ):
            raise ValueError("dependence relationship references an unknown case")
        outcomes = [item.provisional_outcome for item in self.cases]
        if outcomes.count("revolutionary_transformation") != 5 or outcomes.count(
            "non_transformation"
        ) != 5:
            raise ValueError("N-case study requires the accepted five-five contrast")
        trace_statuses = {
            "inherited_source_limited_trace",
            "source_limited_trace",
        }
        all_traces_complete = all(
            item.development_status in trace_statuses for item in self.cases
        )
        if all_traces_complete != (self.lifecycle == "case_tracing_complete"):
            raise ValueError("N-case lifecycle must reflect complete trace coverage")
        if all_traces_complete != (
            self.next_action == "run_bounded_cross_case_comparison"
        ):
            raise ValueError("N-case next action must reflect complete trace coverage")
        return self

    @model_serializer(mode="wrap")
    def _preserve_legacy_semantic_bytes(self, serializer):
        """Do not invent a field in the accepted pre-trace v1 serialization."""

        payload = serializer(self)
        if (
            self.next_action == "develop_france_hungary_source_cohort"
            and not self.completed_trace_manifests
        ):
            payload.pop("completed_trace_manifests", None)
            for case in payload["cases"]:
                if case.get("developed_trace") is None:
                    case.pop("developed_trace", None)
        return payload


def _sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_file_binding(path: Path, binding: NCaseArtifactBinding, label: str) -> None:
    observed = _sha256_path(path)
    if observed != binding.file_sha256:
        raise NCaseStudyContractError(
            f"{label} file digest drift: expected {binding.file_sha256}, observed {observed}"
        )


def _resolve_selection_refs(text: str, names_by_ref: Mapping[str, str]) -> str:
    """Retain lineage refs while making cross-references human-readable."""

    resolved = text
    for selection_ref, episode_name in names_by_ref.items():
        resolved = resolved.replace(
            selection_ref, f"{episode_name} [{selection_ref}]"
        )
    return resolved


def load_adoption_specification(path: Path) -> NCaseStudyAdoptionSpecification:
    try:
        return NCaseStudyAdoptionSpecification.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise NCaseStudyContractError(f"invalid N-case adoption specification: {path}") from exc


def load_cohort_adoption_specification(
    path: Path,
) -> NCaseStudyCohortAdoptionSpecification:
    try:
        return NCaseStudyCohortAdoptionSpecification.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise NCaseStudyContractError(
            f"invalid N-case cohort adoption specification: {path}"
        ) from exc


def adopt_source_cohort(
    *,
    study: RevolutionNCaseStudy,
    study_file_sha256: str,
    specification: NCaseStudyCohortAdoptionSpecification,
    compiler_revision: str,
    compiled_at: datetime | None = None,
) -> RevolutionNCaseStudy:
    """Adopt one future source cohort while preserving every accepted artifact."""

    if study.study_id != specification.study_id:
        raise NCaseStudyContractError("N-case cohort-adoption study identity drift")
    if study_file_sha256 != specification.base_study.file_sha256:
        raise NCaseStudyContractError("base N-case study file digest drift")
    if sha256_json(study) != specification.base_study.semantic_sha256:
        raise NCaseStudyContractError("base N-case study semantic digest drift")
    if (
        study.accepted_selection.semantic_sha256
        != specification.accepted_selection_sha256
    ):
        raise NCaseStudyContractError("accepted selection semantic digest drift")

    cohort = specification.source_cohort
    existing_cohort_ids = {item.cohort_id for item in study.source_cohorts}
    existing_orders = {item.execution_order for item in study.source_cohorts}
    existing_case_ids = {
        case_id for item in study.source_cohorts for case_id in item.case_ids
    }
    if cohort.cohort_id in existing_cohort_ids:
        raise NCaseStudyContractError("source cohort identity already exists")
    if cohort.execution_order in existing_orders:
        raise NCaseStudyContractError("source cohort execution order already exists")
    if set(cohort.case_ids) & existing_case_ids:
        raise NCaseStudyContractError("source cohorts must be case-disjoint")

    cases_by_id = {item.case_id: item for item in study.cases}
    if set(cohort.case_ids) - set(cases_by_id):
        raise NCaseStudyContractError("source cohort references an unselected case")
    if any(
        cases_by_id[case_id].development_status != "selected_pending"
        for case_id in cohort.case_ids
    ):
        raise NCaseStudyContractError(
            "new source cohort may adopt only selected-pending cases"
        )

    cases = [
        item.model_copy(
            update={
                "development_status": "source_cohort_frozen",
                "source_cohort_id": cohort.cohort_id,
            }
        )
        if item.case_id in set(cohort.case_ids)
        else item
        for item in study.cases
    ]
    source_cohorts = sorted(
        [*study.source_cohorts, cohort], key=lambda item: item.execution_order
    )
    non_claims = list(study.non_claims)
    non_claims.extend(
        item for item in specification.non_claims if item not in non_claims
    )
    return RevolutionNCaseStudy.model_validate(
        study.model_copy(
            update={
                "cases": cases,
                "source_cohorts": source_cohorts,
                "non_claims": non_claims,
                "compiled_at": compiled_at or specification.frozen_at,
                "compiler_revision": compiler_revision,
            }
        ).model_dump(mode="python")
    )


def compile_ncase_study(
    *,
    specification: NCaseStudyAdoptionSpecification,
    selected_set_path: Path,
    case_inventory_path: Path,
    inherited_trace_root: Path,
    completed_cohort_trace_roots: Mapping[str, Path],
    compiler_revision: str,
    compiled_at: datetime | None = None,
) -> RevolutionNCaseStudy:
    """Adopt exact ten-case selection while preserving v1 anchor trace lineage."""

    _require_file_binding(selected_set_path, specification.accepted_selection, "selection")
    _require_file_binding(case_inventory_path, specification.case_inventory, "inventory")
    manifest_path = inherited_trace_root / "manifest.json"
    _require_file_binding(
        manifest_path, specification.inherited_trace_manifest, "anchor trace manifest"
    )
    selected = AcceptedTenCaseSelectedSet.model_validate_json(
        selected_set_path.read_text(encoding="utf-8")
    )
    if artifact_sha256(selected) != specification.accepted_selection.semantic_sha256:
        raise NCaseStudyContractError("accepted selection semantic digest drift")
    inventory, _ = load_case_inventory(case_inventory_path)
    inventory_by_id = {item.case_id: item for item in inventory}
    names_by_ref = {
        item.selection_ref: item.episode_name for item in selected.selected
    }
    manifest = RevolutionCaseTraceManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    inherited_by_id = {item.case_id: item for item in specification.inherited_case_traces}
    manifest_by_id = {item.case_id: item for item in manifest.cases}
    if set(inherited_by_id) != set(specification.stable_anchor_case_ids):
        raise NCaseStudyContractError("inherited trace binding identity drift")
    trace_artifacts: dict[str, NCaseArtifactBinding] = {}
    for case_id, binding in inherited_by_id.items():
        manifest_item = manifest_by_id.get(case_id)
        if manifest_item is None or manifest_item.case_trace is None:
            raise NCaseStudyContractError(f"anchor trace missing from manifest: {case_id}")
        trace_path = inherited_trace_root / manifest_item.case_trace.path
        _require_file_binding(trace_path, binding.artifact, f"anchor trace {case_id}")
        trace = CaseTrace.model_validate_json(trace_path.read_text(encoding="utf-8"))
        if trace.case_id != case_id or sha256_json(trace) != binding.artifact.semantic_sha256:
            raise NCaseStudyContractError(f"anchor trace semantic drift: {case_id}")
        if manifest.selected_set.sha256 != binding.inherited_selected_set_sha256:
            raise NCaseStudyContractError(f"anchor selected-set lineage drift: {case_id}")
        trace_artifacts[case_id] = binding.artifact

    cohorts_by_id = {item.cohort_id: item for item in specification.source_cohorts}
    cohort_by_case_id = {
        case_id: cohort
        for cohort in specification.source_cohorts
        for case_id in cohort.case_ids
    }
    completed_bindings_by_id = {
        item.cohort_id: item for item in specification.completed_cohort_traces
    }
    if set(completed_cohort_trace_roots) != set(completed_bindings_by_id):
        raise NCaseStudyContractError(
            "completed cohort trace roots must cover completed bindings exactly"
        )
    developed_trace_artifacts: dict[str, NCaseArtifactBinding] = {}
    for cohort_id, completed_binding in completed_bindings_by_id.items():
        cohort = cohorts_by_id[cohort_id]
        completed_root = completed_cohort_trace_roots[cohort_id]
        completed_manifest_path = completed_root / "manifest.json"
        _require_file_binding(
            completed_manifest_path,
            completed_binding.trace_manifest,
            f"completed cohort trace manifest {cohort_id}",
        )
        completed_manifest = RevolutionCaseTraceManifest.model_validate_json(
            completed_manifest_path.read_text(encoding="utf-8")
        )
        if completed_manifest.lifecycle not in {"accepted", "source_limited"}:
            raise NCaseStudyContractError(
                f"completed cohort trace is not terminal: {cohort_id}"
            )
        if (
            completed_manifest.selected_set.sha256
            != specification.accepted_selection.file_sha256
        ):
            raise NCaseStudyContractError(
                f"completed cohort selected-set lineage drift: {cohort_id}"
            )
        completed_by_id = {
            item.case_id: item for item in completed_binding.case_traces
        }
        completed_manifest_by_id = {
            item.case_id: item for item in completed_manifest.cases
        }
        if (
            set(completed_by_id) != set(cohort.case_ids)
            or set(completed_manifest_by_id) != set(cohort.case_ids)
        ):
            raise NCaseStudyContractError(
                f"completed cohort case identity drift: {cohort_id}"
            )
        for case_id, completed_case_binding in completed_by_id.items():
            manifest_item = completed_manifest_by_id.get(case_id)
            if manifest_item is None or manifest_item.case_trace is None:
                raise NCaseStudyContractError(
                    f"completed cohort trace missing from manifest: {case_id}"
                )
            trace_path = completed_root / manifest_item.case_trace.path
            _require_file_binding(
                trace_path, completed_case_binding.artifact, f"developed trace {case_id}"
            )
            trace = CaseTrace.model_validate_json(trace_path.read_text(encoding="utf-8"))
            if (
                trace.case_id != case_id
                or trace.lifecycle != "source_limited"
                or sha256_json(trace) != completed_case_binding.artifact.semantic_sha256
            ):
                raise NCaseStudyContractError(f"developed trace semantic drift: {case_id}")
            developed_trace_artifacts[case_id] = completed_case_binding.artifact

    case_by_ref = {item.selection_ref: item.case_id for item in selected.selected}
    cases: list[NCaseStudyCase] = []
    for assignment in selected.selected:
        inventory_case = inventory_by_id.get(assignment.case_id)
        if inventory_case is None:
            raise NCaseStudyContractError(
                f"accepted case missing from inventory: {assignment.case_id}"
            )
        if (
            inventory_case.episode_name != assignment.episode_name
            or inventory_case.provisional_outcome != assignment.provisional_outcome
        ):
            raise NCaseStudyContractError(
                f"selection/inventory identity drift: {assignment.case_id}"
            )
        development_status: Literal[
            "inherited_source_limited_trace",
            "source_limited_trace",
            "source_cohort_frozen",
            "selected_pending",
        ]
        if assignment.case_id in trace_artifacts:
            development_status = "inherited_source_limited_trace"
            resolved_cohort_id = None
            trace_binding = trace_artifacts[assignment.case_id]
            developed_trace_binding = None
        elif assignment.case_id in developed_trace_artifacts:
            development_status = "source_limited_trace"
            resolved_cohort_id = cohort_by_case_id[assignment.case_id].cohort_id
            trace_binding = None
            developed_trace_binding = developed_trace_artifacts[assignment.case_id]
        elif assignment.case_id in cohort_by_case_id:
            development_status = "source_cohort_frozen"
            resolved_cohort_id = cohort_by_case_id[assignment.case_id].cohort_id
            trace_binding = None
            developed_trace_binding = None
        else:
            development_status = "selected_pending"
            resolved_cohort_id = None
            trace_binding = None
            developed_trace_binding = None
        cases.append(
            NCaseStudyCase(
                selection_ref=assignment.selection_ref,
                case_id=assignment.case_id,
                episode_name=assignment.episode_name,
                temporal_start=inventory_case.temporal_start,
                temporal_end=inventory_case.temporal_end,
                provisional_outcome=assignment.provisional_outcome,
                slot_ids=assignment.slot_ids,
                selection_rationale=_resolve_selection_refs(
                    assignment.rationale, names_by_ref
                ),
                verification_needs=[
                    _resolve_selection_refs(item, names_by_ref)
                    for item in assignment.verification_needs
                ],
                development_status=development_status,
                source_cohort_id=resolved_cohort_id,
                inherited_trace=trace_binding,
                developed_trace=developed_trace_binding,
            )
        )

    case_status = {item.case_id: item.development_status for item in cases}
    blocks = []
    for block in selected.comparison_blocks:
        case_ids = [case_by_ref[ref] for ref in block.case_refs]
        statuses = {case_status[case_id] for case_id in case_ids}
        readiness: Literal[
            "anchor_inspectable",
            "trace_inspectable",
            "partially_source_developed",
            "selected_only",
        ]
        trace_statuses = {"inherited_source_limited_trace", "source_limited_trace"}
        if statuses <= trace_statuses:
            readiness = "trace_inspectable"
        elif statuses & trace_statuses:
            readiness = "partially_source_developed"
        else:
            readiness = "selected_only"
        blocks.append(
            NCaseFocusedComparisonBlock(
                block_id=block.block_id,
                question=_resolve_selection_refs(block.question, names_by_ref),
                case_ids=case_ids,
                rationale=_resolve_selection_refs(block.rationale, names_by_ref),
                dependence_risks=[
                    _resolve_selection_refs(item, names_by_ref)
                    for item in block.dependence_risks
                ],
                readiness=readiness,
            )
        )
    relationships = [
        NCaseDependenceRelationship(
            left_case_id=case_by_ref[edge.left_ref],
            right_case_id=case_by_ref[edge.right_ref],
            relationship=edge.relationship,
            implication=_resolve_selection_refs(edge.implication, names_by_ref),
        )
        for edge in selected.dependence_edges
    ]
    trace_statuses = {"inherited_source_limited_trace", "source_limited_trace"}
    all_traces_complete = all(
        item.development_status in trace_statuses for item in cases
    )
    return RevolutionNCaseStudy(
        schema_version="revolution-ncase-study/v1",
        study_id=specification.study_id,
        accepted_selection=specification.accepted_selection,
        case_inventory=specification.case_inventory,
        inherited_trace_manifest=specification.inherited_trace_manifest,
        completed_trace_manifests=[
            item.trace_manifest for item in specification.completed_cohort_traces
        ],
        stable_anchor_case_ids=specification.stable_anchor_case_ids,
        cases=cases,
        source_cohorts=sorted(
            specification.source_cohorts, key=lambda item: item.execution_order
        ),
        comparison_blocks=blocks,
        dependence_relationships=relationships,
        numerical_inference_status=specification.numerical_inference_status,
        next_action=(
            "run_bounded_cross_case_comparison"
            if all_traces_complete
            else "develop_next_source_cohort"
        ),
        non_claims=specification.non_claims,
        lifecycle=(
            "case_tracing_complete" if all_traces_complete else "source_development"
        ),
        compiled_at=compiled_at or specification.frozen_at,
        compiler_revision=compiler_revision,
    )


def write_ncase_study(path: Path, study: RevolutionNCaseStudy) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(study.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _clean_revision() -> str:
    repo_root = Path(__file__).resolve().parents[1]
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status:
        raise NCaseStudyContractError("N-case adoption checkout must be clean")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specification", type=Path, required=True)
    parser.add_argument("--selected-set", type=Path, required=True)
    parser.add_argument("--case-inventory", type=Path, required=True)
    parser.add_argument("--inherited-trace-root", type=Path, required=True)
    parser.add_argument(
        "--completed-cohort-trace-root",
        action="append",
        default=[],
        metavar="COHORT_ID=PATH",
        help="Repeat once for every completed cohort binding.",
    )
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    completed_roots: dict[str, Path] = {}
    for value in args.completed_cohort_trace_root:
        cohort_id, separator, raw_path = value.partition("=")
        if not separator or not cohort_id or not raw_path:
            raise NCaseStudyContractError(
                "--completed-cohort-trace-root must use COHORT_ID=PATH"
            )
        if cohort_id in completed_roots:
            raise NCaseStudyContractError(
                f"duplicate completed cohort trace root: {cohort_id}"
            )
        completed_roots[cohort_id] = Path(raw_path).expanduser().resolve()
    study = compile_ncase_study(
        specification=load_adoption_specification(args.specification),
        selected_set_path=args.selected_set.expanduser().resolve(),
        case_inventory_path=args.case_inventory.expanduser().resolve(),
        inherited_trace_root=args.inherited_trace_root.expanduser().resolve(),
        completed_cohort_trace_roots=completed_roots,
        compiler_revision=_clean_revision(),
    )
    write_ncase_study(args.output.expanduser().resolve(), study)
    print(json.dumps(study.model_dump(mode="json"), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
