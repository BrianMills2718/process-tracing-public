"""Typed full-case to N-case comparison seam for the revolution MVP.

The historical N-case comparison consumes compact ``CaseTrace/v1`` artifacts.
The terminal comparison must not.  This module defines the strict projection
that a completed full case supplies, validates it against an exact full-case
surface catalog, and materializes the ten-case input set used by the future
``revolution-ncase-comparative-study/v2`` consumer.

Semantic interpretation remains LLM-produced or human-produced.  The code only
enforces lineage, coverage, reference, role, and no-strengthening invariants.
"""

from __future__ import annotations

import json
import hashlib
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from pt.revolution_case_trace import sha256_json
from pt.revolution_ncase_study import RevolutionNCaseStudy
from pt.schemas_study import RivalRelationshipType, StableId, StrictStudyModel


_SHA256_PATTERN = r"^[0-9a-f]{64}$"
ACCEPTED_COMPARATIVE_PROTOCOL_SHA256 = (
    "170940da2eba5fffa29afe03f1b0c6f2989be27a162ab5f33df8cc06f4f0dfee"
)

CommonQuestionId = Literal[
    "cq_outcome",
    "cq_mobilization",
    "cq_coercion",
    "cq_elites",
    "cq_external",
    "cq_sequence",
    "cq_rivals",
    "cq_limits",
]
COMMON_QUESTION_IDS: tuple[CommonQuestionId, ...] = (
    "cq_outcome",
    "cq_mobilization",
    "cq_coercion",
    "cq_elites",
    "cq_external",
    "cq_sequence",
    "cq_rivals",
    "cq_limits",
)
FullCaseFindingKind = Literal[
    "outcome",
    "mobilization",
    "coercion",
    "elite_alignment",
    "external_path",
    "sequence",
    "rival_appraisal",
    "source_limit",
]
QUESTION_FINDING_KINDS: dict[CommonQuestionId, FullCaseFindingKind] = {
    "cq_outcome": "outcome",
    "cq_mobilization": "mobilization",
    "cq_coercion": "coercion",
    "cq_elites": "elite_alignment",
    "cq_external": "external_path",
    "cq_sequence": "sequence",
    "cq_rivals": "rival_appraisal",
    "cq_limits": "source_limit",
}

SharedConstructId = Literal[
    "authority_displacement",
    "challenger_organization",
    "mass_mobilization",
    "coercive_apparatus_alignment",
    "elite_alignment",
    "external_constraint_or_support",
    "institutional_substitution",
    "information_diffusion",
    "restoration_or_closure",
]
SHARED_CONSTRUCT_IDS: tuple[SharedConstructId, ...] = (
    "authority_displacement",
    "challenger_organization",
    "mass_mobilization",
    "coercive_apparatus_alignment",
    "elite_alignment",
    "external_constraint_or_support",
    "institutional_substitution",
    "information_diffusion",
    "restoration_or_closure",
)

CrossCaseExplanationId = Literal[
    "xf_coercive_alignment",
    "xf_elite_authority_fracture",
    "xf_organizational_conversion",
    "xf_external_constraint",
    "xf_conjunctural_sequence",
    "xf_boundary_or_source_artifact",
]
CROSS_CASE_EXPLANATION_IDS: tuple[CrossCaseExplanationId, ...] = (
    "xf_coercive_alignment",
    "xf_elite_authority_fracture",
    "xf_organizational_conversion",
    "xf_external_constraint",
    "xf_conjunctural_sequence",
    "xf_boundary_or_source_artifact",
)

AnswerStatus = Literal[
    "observed",
    "contested",
    "unresolved",
    "not_observed_in_corpus",
    "not_applicable",
]
ComparabilityDisposition = Literal[
    "comparable",
    "partially_comparable",
    "construct_boundary_only",
    "not_comparable",
]
MechanismStatus = Literal[
    "observed",
    "contested",
    "unresolved",
    "observed_sequence",
    "supported_causal_link",
    "contested_causal_link",
    "unresolved_link",
]
SharedMechanismFunction = Literal[
    "mobilization",
    "challenger_coordination",
    "coercive_response",
    "elite_realignment",
    "external_transmission",
    "institutional_substitution",
    "authority_displacement",
    "restoration_or_closure",
]
SensitivityDimension = Literal[
    "boundary",
    "construct_harmonization",
    "explanation_partition",
    "source_coverage",
    "strongest_alternative",
]

BLOCK_REQUIRED_CONSTRUCTS: dict[str, frozenset[SharedConstructId]] = {
    "anchor_opposite_pathway": frozenset(
        {
            "mass_mobilization",
            "coercive_apparatus_alignment",
            "elite_alignment",
            "institutional_substitution",
            "restoration_or_closure",
        }
    ),
    "russia_sequence": frozenset(
        {
            "challenger_organization",
            "mass_mobilization",
            "coercive_apparatus_alignment",
            "elite_alignment",
            "institutional_substitution",
        }
    ),
    "late_cold_war_contrasts": frozenset(
        {
            "coercive_apparatus_alignment",
            "elite_alignment",
            "external_constraint_or_support",
            "information_diffusion",
            "institutional_substitution",
        }
    ),
    "transformation_and_boundary_scope": frozenset(
        {
            "authority_displacement",
            "challenger_organization",
            "institutional_substitution",
            "external_constraint_or_support",
        }
    ),
    "nontransformation_deviance": frozenset(
        {
            "restoration_or_closure",
            "coercive_apparatus_alignment",
            "challenger_organization",
            "elite_alignment",
            "external_constraint_or_support",
        }
    ),
}

MAY_1968_CASE_ID = "case_00adb6a1581564863393"


class FullCaseProjectionContractError(ValueError):
    """Raised when a full-case comparison projection violates its frozen seam."""


def _require_unique(values: Sequence[object], label: str) -> None:
    rendered = [json.dumps(value, sort_keys=True) for value in values]
    if len(rendered) != len(set(rendered)):
        raise ValueError(f"{label} must be unique")


class FullCaseFinding(StrictStudyModel):
    """One accepted full-case finding exposed to the projection producer."""

    finding_id: StableId
    finding_kind: FullCaseFindingKind
    status: AnswerStatus
    statement: str = Field(min_length=1)
    evidence_anchor_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _anchored_positive_finding(self) -> FullCaseFinding:
        _require_unique(self.evidence_anchor_ids, f"anchors for {self.finding_id}")
        if self.status in {"observed", "contested"} and not self.evidence_anchor_ids:
            raise ValueError("observed or contested full-case findings require evidence anchors")
        return self


class FullCaseMechanismSurface(StrictStudyModel):
    """One accepted stage or edge that a projection may preserve or weaken."""

    surface_id: StableId
    surface_kind: Literal["stage", "edge"]
    status: MechanismStatus
    statement: str = Field(min_length=1)
    evidence_anchor_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _coherent_surface(self) -> FullCaseMechanismSurface:
        _require_unique(self.evidence_anchor_ids, f"anchors for {self.surface_id}")
        if self.status not in {"unresolved", "unresolved_link"} and not self.evidence_anchor_ids:
            raise ValueError("resolved or contested mechanism surfaces require evidence anchors")
        return self


class FullCaseRivalRelationshipSurface(StrictStudyModel):
    relationship_id: StableId
    left_rival_id: StableId
    right_rival_id: StableId
    relationship_types: list[RivalRelationshipType] = Field(min_length=1)
    case_interpretation: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_relationship(self) -> FullCaseRivalRelationshipSurface:
        if self.left_rival_id == self.right_rival_id:
            raise ValueError("catalog rival relationship requires distinct rivals")
        _require_unique(
            self.relationship_types,
            f"catalog relationship types for {self.relationship_id}",
        )
        return self


class FullCaseNextEvidenceSurface(StrictStudyModel):
    """Exact full-case research-agenda surface available to a projection."""

    target_id: StableId
    evidence_needed: str = Field(min_length=1)
    source_role: str = Field(min_length=1)
    decision_it_could_change: str = Field(min_length=1)
    availability_nonclaim: str = Field(min_length=1)


class FullCaseComparativeSourceCatalog(StrictStudyModel):
    """Exact accepted full-case surfaces available to one projection."""

    schema_version: Literal["full-case-comparative-source-catalog/v1"]
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    full_case_semantic_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_packet_sha256: str = Field(pattern=_SHA256_PATTERN)
    full_case_status: Literal["accepted_complete", "source_limited_complete"]
    findings: list[FullCaseFinding] = Field(min_length=8)
    mechanism_surfaces: list[FullCaseMechanismSurface] = Field(min_length=1)
    rival_relationships: list[FullCaseRivalRelationshipSurface] = Field(min_length=1)
    local_rival_ids: list[StableId] = Field(min_length=2)
    focused_block_ids: list[StableId] = Field(min_length=1)
    source_limit_statements: list[str] = Field(default_factory=list)
    next_evidence_surfaces: list[FullCaseNextEvidenceSurface] = Field(
        default_factory=list
    )
    nonclaims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_catalog(self) -> FullCaseComparativeSourceCatalog:
        _require_unique([item.finding_id for item in self.findings], "finding IDs")
        _require_unique(
            [(item.surface_kind, item.surface_id) for item in self.mechanism_surfaces],
            "mechanism surfaces",
        )
        _require_unique(
            [item.relationship_id for item in self.rival_relationships],
            "catalog rival relationship IDs",
        )
        _require_unique(
            [
                tuple(sorted((item.left_rival_id, item.right_rival_id)))
                for item in self.rival_relationships
            ],
            "catalog rival relationship pairs",
        )
        _require_unique(self.local_rival_ids, "local rival IDs")
        _require_unique(self.focused_block_ids, "focused block IDs")
        _require_unique(self.source_limit_statements, "catalog source-limit statements")
        _require_unique(
            [item.target_id for item in self.next_evidence_surfaces],
            "catalog next-evidence target IDs",
        )
        _require_unique(self.nonclaims, "full-case nonclaims")
        required_finding_kinds = set(QUESTION_FINDING_KINDS.values())
        if not required_finding_kinds <= {item.finding_kind for item in self.findings}:
            raise ValueError("full-case catalog must expose every common-question finding kind")
        return self


class ProjectionFindingRef(StrictStudyModel):
    finding_id: StableId
    evidence_anchor_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_anchors(self) -> ProjectionFindingRef:
        _require_unique(self.evidence_anchor_ids, f"projection anchors for {self.finding_id}")
        return self


class ProjectionMechanismRef(StrictStudyModel):
    surface_id: StableId
    surface_kind: Literal["stage", "edge"]
    projected_status: MechanismStatus
    shared_function: SharedMechanismFunction
    evidence_anchor_ids: list[StableId] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_anchors(self) -> ProjectionMechanismRef:
        _require_unique(self.evidence_anchor_ids, f"projection anchors for {self.surface_id}")
        return self


class OutcomeComponent(StrictStudyModel):
    component_id: StableId
    status: AnswerStatus
    finding: str = Field(min_length=1)
    finding_refs: list[ProjectionFindingRef] = Field(min_length=1)


class BoundaryAndOutcome(StrictStudyModel):
    temporal_start: str = Field(min_length=1)
    temporal_end: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    outcome_classification: Literal[
        "revolutionary_transformation", "non_transformation", "indeterminate"
    ]
    selection_outcome_consistency: Literal["confirmed", "revised", "unresolved"]
    outcome_components: list[OutcomeComponent] = Field(min_length=1)
    alternative_boundary: str = Field(min_length=1)
    outcome_coding_audit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_components(self) -> BoundaryAndOutcome:
        _require_unique([item.component_id for item in self.outcome_components], "outcome components")
        return self


class CommonQuestionAnswer(StrictStudyModel):
    question_id: CommonQuestionId
    status: AnswerStatus
    finding: str = Field(min_length=1)
    finding_refs: list[ProjectionFindingRef] = Field(min_length=1)
    limits: list[str] = Field(min_length=1)


class LocalRivalDisposition(StrictStudyModel):
    rival_id: StableId
    label: str = Field(min_length=1)
    disposition: Literal[
        "retained",
        "partially_supported",
        "weakened",
        "unresolved",
        "not_testable",
    ]
    finding_refs: list[ProjectionFindingRef] = Field(min_length=1)


class LocalRivalRelationship(StrictStudyModel):
    left_rival_id: StableId
    right_rival_id: StableId
    relationship: Literal["competing", "compatible", "nested", "sequential", "conjunctural"]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _different_rivals(self) -> LocalRivalRelationship:
        if self.left_rival_id == self.right_rival_id:
            raise ValueError("a rival relationship requires two different rivals")
        return self


class LocalRivalSummary(StrictStudyModel):
    rivals: list[LocalRivalDisposition] = Field(min_length=2)
    relationships: list[LocalRivalRelationship] = Field(min_length=1)
    strongest_surviving_alternative: str = Field(min_length=1)
    cross_case_family_ids: list[CrossCaseExplanationId] = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_rivals(self) -> LocalRivalSummary:
        rival_ids = [item.rival_id for item in self.rivals]
        _require_unique(rival_ids, "projected local rival IDs")
        known = set(rival_ids)
        for item in self.relationships:
            if {item.left_rival_id, item.right_rival_id} - known:
                raise ValueError("rival relationship references an unknown local rival")
        _require_unique(self.cross_case_family_ids, "cross-case explanation-family IDs")
        return self


class ComparativeConstructEntry(StrictStudyModel):
    construct_id: SharedConstructId
    common_question_ids: list[CommonQuestionId] = Field(min_length=1)
    local_definition: str = Field(min_length=1)
    temporal_interval: str = Field(min_length=1)
    status: AnswerStatus
    finding: str = Field(min_length=1)
    finding_refs: list[ProjectionFindingRef] = Field(min_length=1)
    rival_ids: list[StableId] = Field(default_factory=list)
    mechanism_refs: list[ProjectionMechanismRef] = Field(default_factory=list)
    comparability: ComparabilityDisposition
    comparability_rationale: str = Field(min_length=1)
    source_limits: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_construct_refs(self) -> ComparativeConstructEntry:
        _require_unique(self.common_question_ids, f"questions for {self.construct_id}")
        _require_unique(self.rival_ids, f"rivals for {self.construct_id}")
        _require_unique(
            [(item.surface_kind, item.surface_id) for item in self.mechanism_refs],
            f"mechanism refs for {self.construct_id}",
        )
        if self.status in {"observed", "contested"} and not any(
            ref.evidence_anchor_ids for ref in self.finding_refs
        ):
            raise ValueError("observed or contested constructs require exact evidence anchors")
        return self


class SourceAndContextLimits(StrictStudyModel):
    coverage_limits: list[str] = Field(min_length=1)
    context_criticism: list[str] = Field(min_length=1)
    dependence_limits: list[str] = Field(min_length=1)
    translation_or_mediation_limits: list[str] = Field(min_length=1)


class BlockEligibility(StrictStudyModel):
    block_id: StableId
    disposition: Literal["eligible", "construct_boundary_only", "not_eligible"]
    rationale: str = Field(min_length=1)


class SensitivityInput(StrictStudyModel):
    dimension: SensitivityDimension
    primary_specification: str = Field(min_length=1)
    alternative_specification: str = Field(min_length=1)
    affected_surface_ids: list[StableId] = Field(min_length=1)
    rationale: str = Field(min_length=1)


class ComparativeNextEvidence(StrictStudyModel):
    target_id: StableId
    evidence_needed: str = Field(min_length=1)
    decision_it_could_change: str = Field(min_length=1)
    availability_nonclaim: str = Field(min_length=1)


class FullCaseComparativeProjection(StrictStudyModel):
    """Lossy, comparison-specific projection of one completed full case."""

    schema_version: Literal["full-case-comparative-projection/v1"]
    protocol_sha256: str = Field(pattern=_SHA256_PATTERN)
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    full_case_semantic_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_packet_sha256: str = Field(pattern=_SHA256_PATTERN)
    projection_status: Literal["proposed", "accepted"]
    producer_trace_id: str = Field(min_length=1)
    audit_trace_id: str = Field(min_length=1)
    projection_audit_sha256: str = Field(pattern=_SHA256_PATTERN)
    boundary_and_outcome: BoundaryAndOutcome
    common_question_answers: list[CommonQuestionAnswer] = Field(min_length=8, max_length=8)
    local_rival_summary: LocalRivalSummary
    construct_entries: list[ComparativeConstructEntry] = Field(min_length=1)
    mechanism_projection: list[ProjectionMechanismRef] = Field(min_length=1)
    source_and_context_limits: SourceAndContextLimits
    block_eligibility: list[BlockEligibility] = Field(min_length=1)
    sensitivity_inputs: list[SensitivityInput] = Field(min_length=4)
    next_evidence: list[ComparativeNextEvidence] = Field(min_length=1)
    nonclaims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_projection(self) -> FullCaseComparativeProjection:
        question_ids = [item.question_id for item in self.common_question_answers]
        if set(question_ids) != set(COMMON_QUESTION_IDS):
            raise ValueError("projection must answer all eight common questions exactly once")
        _require_unique(question_ids, "common question IDs")
        _require_unique([item.construct_id for item in self.construct_entries], "construct IDs")
        _require_unique(
            [(item.surface_kind, item.surface_id) for item in self.mechanism_projection],
            "mechanism projection refs",
        )
        _require_unique([item.block_id for item in self.block_eligibility], "block eligibility IDs")
        dimensions = {item.dimension for item in self.sensitivity_inputs}
        required = {"boundary", "construct_harmonization", "explanation_partition", "source_coverage"}
        if not required <= dimensions:
            raise ValueError("projection is missing a mandatory sensitivity input")
        _require_unique([item.dimension for item in self.sensitivity_inputs], "sensitivity dimensions")
        _require_unique([item.target_id for item in self.next_evidence], "next-evidence target IDs")
        _require_unique(self.nonclaims, "projection nonclaims")
        if self.projection_status == "accepted":
            if self.producer_trace_id == self.audit_trace_id:
                raise ValueError("accepted projection requires separate producer and audit traces")
            if self.projection_audit_sha256 == "0" * 64:
                raise ValueError("accepted projection requires exact audit lineage")
        return self


ProjectionAuditTargetKind = Literal[
    "boundary",
    "question",
    "rival",
    "relationship",
    "construct",
    "stage",
    "edge",
    "source_limits",
    "block",
    "sensitivity",
    "next_evidence",
]


class ProjectionAuditItem(StrictStudyModel):
    target_kind: ProjectionAuditTargetKind
    target_id: StableId
    disposition: Literal["retain", "block_for_revision"]
    rationale: str = Field(min_length=1)


class FullCaseComparativeProjectionAudit(StrictStudyModel):
    """Separate exhaustive audit of one comparison-specific projection."""

    schema_version: Literal["full-case-comparative-projection-audit/v1"]
    audit_id: StableId
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    item_audits: list[ProjectionAuditItem] = Field(min_length=1)
    no_strengthening_audit: str = Field(min_length=1)
    comparability_audit: str = Field(min_length=1)
    source_context_audit: str = Field(min_length=1)
    nonclaim_audit: str = Field(min_length=1)
    disposition: Literal["accepted", "blocked_for_revision"]
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _coherent_audit(self) -> FullCaseComparativeProjectionAudit:
        _require_unique(
            [(item.target_kind, item.target_id) for item in self.item_audits],
            "projection audit targets",
        )
        blocked = any(item.disposition == "block_for_revision" for item in self.item_audits)
        if (self.disposition == "blocked_for_revision") != blocked:
            raise ValueError("projection audit disposition must agree with item blockers")
        return self


class FullCaseComparativeProjectionRepair(StrictStudyModel):
    """Target-only replacements for one separately rejected projection."""

    schema_version: Literal["full-case-comparative-projection-repair/v1"]
    repair_id: StableId
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    proposal_sha256: str = Field(pattern=_SHA256_PATTERN)
    audit_sha256: str = Field(pattern=_SHA256_PATTERN)
    boundary_replacement: BoundaryAndOutcome | None = None
    question_replacements: list[CommonQuestionAnswer] = Field(default_factory=list)
    rival_replacements: list[LocalRivalDisposition] = Field(default_factory=list)
    relationship_replacements: list[LocalRivalRelationship] = Field(default_factory=list)
    construct_replacements: list[ComparativeConstructEntry] = Field(default_factory=list)
    mechanism_replacements: list[ProjectionMechanismRef] = Field(default_factory=list)
    source_limits_replacement: SourceAndContextLimits | None = None
    block_replacements: list[BlockEligibility] = Field(default_factory=list)
    sensitivity_replacements: list[SensitivityInput] = Field(default_factory=list)
    next_evidence_replacements: list[ComparativeNextEvidence] = Field(default_factory=list)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_repair_surfaces(self) -> FullCaseComparativeProjectionRepair:
        _require_unique(
            [item.question_id for item in self.question_replacements],
            "projection repair questions",
        )
        _require_unique(
            [item.rival_id for item in self.rival_replacements],
            "projection repair rivals",
        )
        _require_unique(
            [
                tuple(sorted((item.left_rival_id, item.right_rival_id)))
                for item in self.relationship_replacements
            ],
            "projection repair relationships",
        )
        _require_unique(
            [item.construct_id for item in self.construct_replacements],
            "projection repair constructs",
        )
        _require_unique(
            [(item.surface_kind, item.surface_id) for item in self.mechanism_replacements],
            "projection repair mechanisms",
        )
        _require_unique(
            [item.block_id for item in self.block_replacements],
            "projection repair blocks",
        )
        _require_unique(
            [item.dimension for item in self.sensitivity_replacements],
            "projection repair sensitivities",
        )
        _require_unique(
            [item.target_id for item in self.next_evidence_replacements],
            "projection repair next evidence",
        )
        return self


class TerminalProjectionSet(StrictStudyModel):
    """Exact ten-projection input required by the terminal N-case consumer."""

    schema_version: Literal["revolution-terminal-projection-set/v1"]
    ncase_study_semantic_sha256: str = Field(pattern=_SHA256_PATTERN)
    protocol_sha256: str = Field(pattern=_SHA256_PATTERN)
    projection_semantic_sha256s: dict[str, str]
    projections: list[FullCaseComparativeProjection] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def _coherent_set(self) -> TerminalProjectionSet:
        case_ids = [item.case_id for item in self.projections]
        _require_unique(case_ids, "terminal projection cases")
        if set(self.projection_semantic_sha256s) != set(case_ids):
            raise ValueError("terminal projection digests must cover all cases")
        if {item.protocol_sha256 for item in self.projections} != {self.protocol_sha256}:
            raise ValueError("terminal projections must share one protocol revision")
        if self.projection_semantic_sha256s != {
            item.case_id: sha256_json(item) for item in self.projections
        }:
            raise ValueError("terminal projection semantic digest drift")
        return self


class TerminalProjectionInput(StrictStudyModel):
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    projection_data_uri: str = Field(pattern=r"^data://")
    projection_file_sha256: str = Field(pattern=_SHA256_PATTERN)
    source_catalog_data_uri: str = Field(pattern=r"^data://")
    source_catalog_file_sha256: str = Field(pattern=_SHA256_PATTERN)


class TerminalProjectionInputRegistry(StrictStudyModel):
    """Exact data-root bindings for the ten accepted projection inputs."""

    schema_version: Literal["plan044-terminal-projection-input-registry/v1"]
    ncase_study_data_uri: str = Field(pattern=r"^data://")
    ncase_study_file_sha256: str = Field(pattern=_SHA256_PATTERN)
    cases: list[TerminalProjectionInput] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def _complete_registry(self) -> TerminalProjectionInputRegistry:
        _require_unique([item.case_id for item in self.cases], "registry case IDs")
        _require_unique(
            [item.projection_data_uri for item in self.cases],
            "registry projection URIs",
        )
        _require_unique(
            [item.source_catalog_data_uri for item in self.cases],
            "registry source-catalog URIs",
        )
        return self


_ALLOWED_STATUS_WEAKENING: dict[MechanismStatus, frozenset[MechanismStatus]] = {
    "observed": frozenset({"observed", "contested", "unresolved"}),
    "contested": frozenset({"contested", "unresolved"}),
    "unresolved": frozenset({"unresolved"}),
    "observed_sequence": frozenset({"observed_sequence", "unresolved_link"}),
    "supported_causal_link": frozenset(
        {"supported_causal_link", "contested_causal_link", "observed_sequence", "unresolved_link"}
    ),
    "contested_causal_link": frozenset(
        {"contested_causal_link", "observed_sequence", "unresolved_link"}
    ),
    "unresolved_link": frozenset({"unresolved_link"}),
}

_PROJECTION_RELATIONSHIP_SOURCE_TYPES: dict[str, frozenset[str]] = {
    "competing": frozenset({"mutually_exclusive"}),
    "compatible": frozenset({"compatible", "complementary"}),
    "nested": frozenset({"nested"}),
    "sequential": frozenset({"sequential"}),
    "conjunctural": frozenset({"conjunctural", "complementary"}),
}


def _all_finding_refs(projection: FullCaseComparativeProjection) -> list[ProjectionFindingRef]:
    return [
        *(
            ref
            for component in projection.boundary_and_outcome.outcome_components
            for ref in component.finding_refs
        ),
        *(ref for answer in projection.common_question_answers for ref in answer.finding_refs),
        *(
            ref
            for rival in projection.local_rival_summary.rivals
            for ref in rival.finding_refs
        ),
        *(ref for entry in projection.construct_entries for ref in entry.finding_refs),
    ]


def _all_mechanism_refs(projection: FullCaseComparativeProjection) -> list[ProjectionMechanismRef]:
    return [
        *projection.mechanism_projection,
        *(ref for entry in projection.construct_entries for ref in entry.mechanism_refs),
    ]


def projection_audit_targets(
    projection: FullCaseComparativeProjection,
) -> set[tuple[ProjectionAuditTargetKind, str]]:
    """Return every semantic projection surface requiring a separate disposition."""

    return {
        ("boundary", "boundary_and_outcome"),
        *(("question", item.question_id) for item in projection.common_question_answers),
        *(("rival", item.rival_id) for item in projection.local_rival_summary.rivals),
        *(
            (
                "relationship",
                "__".join(sorted((item.left_rival_id, item.right_rival_id))),
            )
            for item in projection.local_rival_summary.relationships
        ),
        *(("construct", item.construct_id) for item in projection.construct_entries),
        *(
            (item.surface_kind, item.surface_id)
            for item in projection.mechanism_projection
        ),
        ("source_limits", "source_and_context_limits"),
        *(("block", item.block_id) for item in projection.block_eligibility),
        *(("sensitivity", item.dimension) for item in projection.sensitivity_inputs),
        *(("next_evidence", item.target_id) for item in projection.next_evidence),
    }


def _projection_repair_targets(
    repair: FullCaseComparativeProjectionRepair,
) -> set[tuple[str, str]]:
    targets: set[tuple[str, str]] = {
        *(('question', item.question_id) for item in repair.question_replacements),
        *(('rival', item.rival_id) for item in repair.rival_replacements),
        *(
            (
                "relationship",
                "__".join(sorted((item.left_rival_id, item.right_rival_id))),
            )
            for item in repair.relationship_replacements
        ),
        *(('construct', item.construct_id) for item in repair.construct_replacements),
        *(
            (item.surface_kind, item.surface_id)
            for item in repair.mechanism_replacements
        ),
        *(('block', item.block_id) for item in repair.block_replacements),
        *(('sensitivity', item.dimension) for item in repair.sensitivity_replacements),
        *(('next_evidence', item.target_id) for item in repair.next_evidence_replacements),
    }
    if repair.boundary_replacement is not None:
        targets.add(("boundary", "boundary_and_outcome"))
    if repair.source_limits_replacement is not None:
        targets.add(("source_limits", "source_and_context_limits"))
    return targets


def bind_projection_repair_lineage(
    repair: FullCaseComparativeProjectionRepair,
    *,
    proposal: FullCaseComparativeProjection,
    audit: FullCaseComparativeProjectionAudit,
) -> FullCaseComparativeProjectionRepair:
    """Bind code-owned repair lineage without altering repair judgments."""

    return repair.model_copy(
        update={
            "case_id": proposal.case_id,
            "proposal_sha256": sha256_json(proposal),
            "audit_sha256": sha256_json(audit),
        }
    )


def validate_projection_repair(
    repair: FullCaseComparativeProjectionRepair,
    *,
    proposal: FullCaseComparativeProjection,
    audit: FullCaseComparativeProjectionAudit,
) -> FullCaseComparativeProjectionRepair:
    if repair.case_id != proposal.case_id:
        raise FullCaseProjectionContractError("projection repair case identity drift")
    if repair.proposal_sha256 != sha256_json(proposal):
        raise FullCaseProjectionContractError("projection repair proposal lineage drift")
    if repair.audit_sha256 != sha256_json(audit):
        raise FullCaseProjectionContractError("projection repair audit lineage drift")
    blocked = {
        (item.target_kind, item.target_id)
        for item in audit.item_audits
        if item.disposition == "block_for_revision"
    }
    if _projection_repair_targets(repair) != blocked:
        raise FullCaseProjectionContractError(
            "projection repair must replace exactly the blocked targets"
        )
    return repair


def apply_projection_repair(
    repair: FullCaseComparativeProjectionRepair,
    *,
    proposal: FullCaseComparativeProjection,
    audit: FullCaseComparativeProjectionAudit,
) -> FullCaseComparativeProjection:
    validate_projection_repair(repair, proposal=proposal, audit=audit)
    questions = {item.question_id: item for item in repair.question_replacements}
    rivals = {item.rival_id: item for item in repair.rival_replacements}
    relationships = {
        "__".join(sorted((item.left_rival_id, item.right_rival_id))): item
        for item in repair.relationship_replacements
    }
    constructs = {item.construct_id: item for item in repair.construct_replacements}
    mechanisms = {
        (item.surface_kind, item.surface_id): item
        for item in repair.mechanism_replacements
    }
    blocks = {item.block_id: item for item in repair.block_replacements}
    sensitivities = {
        item.dimension: item for item in repair.sensitivity_replacements
    }
    next_evidence = {
        item.target_id: item for item in repair.next_evidence_replacements
    }
    local_rivals = proposal.local_rival_summary.model_copy(
        update={
            "rivals": [
                rivals.get(item.rival_id, item)
                for item in proposal.local_rival_summary.rivals
            ],
            "relationships": [
                relationships.get(
                    "__".join(sorted((item.left_rival_id, item.right_rival_id))),
                    item,
                )
                for item in proposal.local_rival_summary.relationships
            ],
        }
    )
    payload = proposal.model_copy(
        update={
            "boundary_and_outcome": (
                repair.boundary_replacement or proposal.boundary_and_outcome
            ),
            "common_question_answers": [
                questions.get(item.question_id, item)
                for item in proposal.common_question_answers
            ],
            "local_rival_summary": local_rivals,
            "construct_entries": [
                constructs.get(item.construct_id, item)
                for item in proposal.construct_entries
            ],
            "mechanism_projection": [
                mechanisms.get((item.surface_kind, item.surface_id), item)
                for item in proposal.mechanism_projection
            ],
            "source_and_context_limits": (
                repair.source_limits_replacement
                or proposal.source_and_context_limits
            ),
            "block_eligibility": [
                blocks.get(item.block_id, item) for item in proposal.block_eligibility
            ],
            "sensitivity_inputs": [
                sensitivities.get(item.dimension, item)
                for item in proposal.sensitivity_inputs
            ],
            "next_evidence": [
                next_evidence.get(item.target_id, item)
                for item in proposal.next_evidence
            ],
        }
    )
    return FullCaseComparativeProjection.model_validate(payload.model_dump(mode="json"))


def validate_projection_audit(
    audit: FullCaseComparativeProjectionAudit,
    *,
    proposal: FullCaseComparativeProjection,
) -> FullCaseComparativeProjectionAudit:
    if proposal.projection_status != "proposed":
        raise FullCaseProjectionContractError("projection audit requires a proposed projection")
    if audit.case_id != proposal.case_id or audit.proposal_sha256 != sha256_json(proposal):
        raise FullCaseProjectionContractError("projection audit lineage drift")
    actual = {(item.target_kind, item.target_id) for item in audit.item_audits}
    if actual != projection_audit_targets(proposal):
        raise FullCaseProjectionContractError(
            "projection audit must disposition every comparison surface"
        )
    return audit


def bind_projection_audit_target_ids(
    audit: FullCaseComparativeProjectionAudit,
    *,
    proposal: FullCaseComparativeProjection,
) -> FullCaseComparativeProjectionAudit:
    """Bind caller-owned lineage and unordered relationship target identities."""

    expected = projection_audit_targets(proposal)
    rebound: list[ProjectionAuditItem] = []
    for item in audit.item_audits:
        key = (item.target_kind, item.target_id)
        if key in expected or item.target_kind != "relationship":
            rebound.append(item)
            continue
        pair = item.target_id.split("__")
        candidate = (
            "relationship",
            "__".join(sorted(pair)),
        )
        if len(pair) == 2 and candidate in expected:
            rebound.append(item.model_copy(update={"target_id": candidate[1]}))
        else:
            rebound.append(item)
    deduplicated: dict[tuple[str, str], ProjectionAuditItem] = {}
    for item in rebound:
        key = (item.target_kind, item.target_id)
        prior = deduplicated.get(key)
        if prior is None:
            deduplicated[key] = item
            continue
        disposition = (
            "block_for_revision"
            if "block_for_revision" in {prior.disposition, item.disposition}
            else "retain"
        )
        deduplicated[key] = prior.model_copy(
            update={
                "disposition": disposition,
                "rationale": " ".join(dict.fromkeys((prior.rationale, item.rationale))),
            }
        )
    return FullCaseComparativeProjectionAudit.model_validate(
        audit.model_copy(
            update={
                "proposal_sha256": sha256_json(proposal),
                "item_audits": list(deduplicated.values()),
                "disposition": (
                    "blocked_for_revision"
                    if any(
                        item.disposition == "block_for_revision"
                        for item in deduplicated.values()
                    )
                    else "accepted"
                ),
            }
        ).model_dump(mode="json")
    )


def conservatively_complete_projection_audit(
    audit: FullCaseComparativeProjectionAudit,
    *,
    proposal: FullCaseComparativeProjection,
) -> FullCaseComparativeProjectionAudit:
    """Turn omitted required targets into explicit blocks, never acceptances."""

    expected = projection_audit_targets(proposal)
    actual = {(item.target_kind, item.target_id) for item in audit.item_audits}
    missing = sorted(expected - actual)
    if not missing:
        return audit
    additions = [
        ProjectionAuditItem(
            target_kind=target_kind,
            target_id=target_id,
            disposition="block_for_revision",
            rationale=(
                "The separate audit omitted this required target; it cannot be "
                "treated as accepted without an explicit disposition."
            ),
        )
        for target_kind, target_id in missing
    ]
    return FullCaseComparativeProjectionAudit.model_validate(
        audit.model_copy(
            update={
                "item_audits": [*audit.item_audits, *additions],
                "disposition": "blocked_for_revision",
            }
        ).model_dump(mode="json")
    )


def materialize_projection_reaudit(
    repair_audit: FullCaseComparativeProjectionAudit,
    *,
    prior_proposal: FullCaseComparativeProjection,
    revised_proposal: FullCaseComparativeProjection,
    prior_audit: FullCaseComparativeProjectionAudit,
    repair: FullCaseComparativeProjectionRepair,
) -> FullCaseComparativeProjectionAudit:
    """Combine a repair-only audit with exact retained prior dispositions."""

    validate_projection_repair(
        repair,
        proposal=prior_proposal,
        audit=prior_audit,
    )
    if (
        repair_audit.case_id != revised_proposal.case_id
        or repair_audit.proposal_sha256 != sha256_json(revised_proposal)
    ):
        raise FullCaseProjectionContractError("projection re-audit lineage drift")
    repaired_targets = _projection_repair_targets(repair)
    actual_targets = {
        (item.target_kind, item.target_id) for item in repair_audit.item_audits
    }
    if actual_targets != repaired_targets:
        raise FullCaseProjectionContractError(
            "projection re-audit must disposition exactly the repaired targets"
        )
    prior_items = {
        (item.target_kind, item.target_id): item for item in prior_audit.item_audits
    }
    if any(
        item.disposition != "retain"
        for key, item in prior_items.items()
        if key not in repaired_targets
    ):
        raise FullCaseProjectionContractError(
            "projection re-audit cannot carry forward an unresolved retained target"
        )
    repaired_items = {
        (item.target_kind, item.target_id): item
        for item in repair_audit.item_audits
    }
    combined = repair_audit.model_copy(
        update={
            "item_audits": [
                repaired_items.get((item.target_kind, item.target_id), item)
                for item in prior_audit.item_audits
            ]
        }
    )
    materialized = FullCaseComparativeProjectionAudit.model_validate(
        combined.model_dump(mode="json")
    )
    return validate_projection_audit(materialized, proposal=revised_proposal)


def materialize_accepted_projection(
    *,
    proposal: FullCaseComparativeProjection,
    audit: FullCaseComparativeProjectionAudit,
    source: FullCaseComparativeSourceCatalog,
    study: RevolutionNCaseStudy,
    producer_trace_id: str,
    audit_trace_id: str,
) -> FullCaseComparativeProjection:
    """Bind separate producer/audit lineage and accept only a fully retained proposal."""

    validate_projection_against_source(proposal, source=source)
    validate_projection_against_study(proposal, study=study)
    validate_projection_audit(audit, proposal=proposal)
    if audit.disposition != "accepted":
        raise FullCaseProjectionContractError(
            "blocked projection audit cannot materialize an accepted projection"
        )
    return FullCaseComparativeProjection.model_validate(
        {
            **proposal.model_dump(mode="json"),
            "projection_status": "accepted",
            "producer_trace_id": producer_trace_id,
            "audit_trace_id": audit_trace_id,
            "projection_audit_sha256": sha256_json(audit),
        }
    )


def validate_projection_against_source(
    projection: FullCaseComparativeProjection,
    *,
    source: FullCaseComparativeSourceCatalog,
) -> FullCaseComparativeProjection:
    """Bind every projection statement to accepted full-case surfaces."""

    if projection.case_id != source.case_id or projection.episode_name != source.episode_name:
        raise FullCaseProjectionContractError("projection case identity drift")
    if projection.full_case_semantic_sha256 != source.full_case_semantic_sha256:
        raise FullCaseProjectionContractError("projection full-case semantic digest drift")
    if projection.source_packet_sha256 != source.source_packet_sha256:
        raise FullCaseProjectionContractError("projection source-packet digest drift")
    if {item.block_id for item in projection.block_eligibility} != set(source.focused_block_ids):
        raise FullCaseProjectionContractError("projection focused-block coverage drift")
    if not set(source.nonclaims) <= set(projection.nonclaims):
        raise FullCaseProjectionContractError("projection dropped a full-case nonclaim")

    findings = {item.finding_id: item for item in source.findings}
    for finding_ref in _all_finding_refs(projection):
        finding = findings.get(finding_ref.finding_id)
        if finding is None or not set(finding_ref.evidence_anchor_ids) <= set(
            finding.evidence_anchor_ids
        ):
            raise FullCaseProjectionContractError(
                f"unknown or strengthened finding reference: {finding_ref.finding_id}"
            )
    for component in projection.boundary_and_outcome.outcome_components:
        if any(findings[ref.finding_id].finding_kind != "outcome" for ref in component.finding_refs):
            raise FullCaseProjectionContractError("outcome component references a non-outcome finding")
    for answer in projection.common_question_answers:
        expected_kind = QUESTION_FINDING_KINDS[answer.question_id]
        if any(findings[ref.finding_id].finding_kind != expected_kind for ref in answer.finding_refs):
            raise FullCaseProjectionContractError(
                f"common question references the wrong finding kind: {answer.question_id}"
            )
    for rival in projection.local_rival_summary.rivals:
        if any(findings[ref.finding_id].finding_kind != "rival_appraisal" for ref in rival.finding_refs):
            raise FullCaseProjectionContractError("local rival references a non-rival finding")

    mechanisms = {
        (item.surface_kind, item.surface_id): item for item in source.mechanism_surfaces
    }
    for mechanism_ref in _all_mechanism_refs(projection):
        surface = mechanisms.get((mechanism_ref.surface_kind, mechanism_ref.surface_id))
        if surface is None or not set(mechanism_ref.evidence_anchor_ids) <= set(
            surface.evidence_anchor_ids
        ):
            raise FullCaseProjectionContractError(
                "unknown or strengthened mechanism reference: "
                f"{mechanism_ref.surface_kind}/{mechanism_ref.surface_id}"
            )
        if mechanism_ref.projected_status not in _ALLOWED_STATUS_WEAKENING[surface.status]:
            raise FullCaseProjectionContractError(
                f"projection strengthened mechanism status: {mechanism_ref.surface_id}"
            )

    projected_rivals = {item.rival_id for item in projection.local_rival_summary.rivals}
    if projected_rivals != set(source.local_rival_ids):
        raise FullCaseProjectionContractError("projection local-rival coverage drift")
    if source.next_evidence_surfaces and {
        item.target_id for item in projection.next_evidence
    } != {item.target_id for item in source.next_evidence_surfaces}:
        raise FullCaseProjectionContractError(
            "projection next-evidence coverage drift"
        )
    source_relationships = {
        tuple(sorted((item.left_rival_id, item.right_rival_id))): item
        for item in source.rival_relationships
    }
    projected_relationships = {
        tuple(sorted((item.left_rival_id, item.right_rival_id))): item
        for item in projection.local_rival_summary.relationships
    }
    if set(projected_relationships) != set(source_relationships):
        raise FullCaseProjectionContractError("projection local-rival relationship coverage drift")
    for pair, relationship in projected_relationships.items():
        source_types = set(source_relationships[pair].relationship_types)
        if not source_types & _PROJECTION_RELATIONSHIP_SOURCE_TYPES[
            relationship.relationship
        ]:
            raise FullCaseProjectionContractError(
                "projection rival relationship is not licensed by its full-case surface: "
                f"{'__'.join(pair)}"
            )
    for entry in projection.construct_entries:
        if set(entry.rival_ids) - projected_rivals:
            raise FullCaseProjectionContractError(
                f"construct references an unknown local rival: {entry.construct_id}"
            )
    return projection


def conservatively_bind_projection_to_source(
    projection: FullCaseComparativeProjection,
    *,
    source: FullCaseComparativeSourceCatalog,
) -> FullCaseComparativeProjection:
    """Apply only monotonic custody, status, and unambiguous transport constraints."""

    findings = {item.finding_id: item for item in source.findings}
    outcome_components = [
        component
        for component in projection.boundary_and_outcome.outcome_components
        if all(
            ref.finding_id in findings
            and findings[ref.finding_id].finding_kind == "outcome"
            for ref in component.finding_refs
        )
    ]
    mechanisms = {
        (item.surface_kind, item.surface_id): item for item in source.mechanism_surfaces
    }
    source_relationships = {
        tuple(sorted((item.left_rival_id, item.right_rival_id))): item
        for item in source.rival_relationships
    }

    def bind_relationship(item: LocalRivalRelationship) -> LocalRivalRelationship:
        pair = tuple(sorted((item.left_rival_id, item.right_rival_id)))
        surface = source_relationships.get(pair)
        if surface is None:
            return item
        allowed = [
            label
            for label, source_types in _PROJECTION_RELATIONSHIP_SOURCE_TYPES.items()
            if set(surface.relationship_types) & source_types
        ]
        relationship = (
            allowed[0]
            if len(allowed) == 1 and item.relationship not in allowed
            else item.relationship
        )
        source_types = ", ".join(surface.relationship_types)
        prefix = f"Frozen source relationship types: {source_types}. "
        rationale = (
            item.rationale
            if item.rationale.startswith(prefix)
            else (
                f"{prefix}{surface.case_interpretation} "
                f"Projection-label rationale: {item.rationale}"
            )
        )
        return item.model_copy(
            update={"relationship": relationship, "rationale": rationale}
        )

    def bind_mechanism(ref: ProjectionMechanismRef) -> ProjectionMechanismRef:
        surface = mechanisms.get((ref.surface_kind, ref.surface_id))
        if surface is None:
            return ref
        projected_status = (
            ref.projected_status
            if ref.projected_status in _ALLOWED_STATUS_WEAKENING[surface.status]
            else surface.status
        )
        return ref.model_copy(
            update={
                "projected_status": projected_status,
                "evidence_anchor_ids": [
                    anchor
                    for anchor in ref.evidence_anchor_ids
                    if anchor in surface.evidence_anchor_ids
                ],
            }
        )

    bound = projection.model_copy(
        update={
            "boundary_and_outcome": projection.boundary_and_outcome.model_copy(
                update={"outcome_components": outcome_components}
            ),
            "mechanism_projection": [
                bind_mechanism(ref) for ref in projection.mechanism_projection
            ],
            "construct_entries": [
                entry.model_copy(
                    update={
                        "mechanism_refs": [
                            bind_mechanism(ref) for ref in entry.mechanism_refs
                        ]
                    }
                )
                for entry in projection.construct_entries
            ],
            "local_rival_summary": projection.local_rival_summary.model_copy(
                update={
                    "relationships": [
                        bind_relationship(item)
                        for item in projection.local_rival_summary.relationships
                    ],
                    "strongest_surviving_alternative": (
                        "The source-bound rival dispositions above remain open; "
                        "this transport projection adds no ranking among them."
                    ),
                }
            ),
            "nonclaims": list(
                dict.fromkeys([*projection.nonclaims, *source.nonclaims])
            ),
        }
    )
    return FullCaseComparativeProjection.model_validate(bound.model_dump(mode="json"))


def validate_projection_against_study(
    projection: FullCaseComparativeProjection,
    *,
    study: RevolutionNCaseStudy,
) -> FullCaseComparativeProjection:
    """Enforce selected-case, block, construct, outcome, and boundary roles."""

    cases = {item.case_id: item for item in study.cases}
    case = cases.get(projection.case_id)
    if case is None:
        raise FullCaseProjectionContractError("projection case is outside the accepted study")
    blocks = {item.block_id: item for item in study.comparison_blocks}
    expected_blocks = {
        item.block_id for item in study.comparison_blocks if projection.case_id in item.case_ids
    }
    eligibility = {item.block_id: item for item in projection.block_eligibility}
    if set(eligibility) != expected_blocks:
        raise FullCaseProjectionContractError("projection block eligibility does not match the study")
    if set(eligibility) - set(BLOCK_REQUIRED_CONSTRUCTS) or set(eligibility) - set(blocks):
        raise FullCaseProjectionContractError("projection references an unsupported focused block")

    required_constructs = set().union(
        *(BLOCK_REQUIRED_CONSTRUCTS[block_id] for block_id in expected_blocks)
    )
    actual_constructs = {item.construct_id for item in projection.construct_entries}
    if not required_constructs <= actual_constructs:
        missing = sorted(required_constructs - actual_constructs)
        raise FullCaseProjectionContractError(
            f"projection omits block-required constructs: {', '.join(missing)}"
        )

    if projection.case_id == MAY_1968_CASE_ID:
        if any(item.disposition != "construct_boundary_only" for item in eligibility.values()):
            raise FullCaseProjectionContractError("May 1968 must remain construct-boundary-only")
        if any(item.comparability != "construct_boundary_only" for item in projection.construct_entries):
            raise FullCaseProjectionContractError("May 1968 constructs must remain boundary-only")
    elif any(item.disposition == "construct_boundary_only" for item in eligibility.values()):
        raise FullCaseProjectionContractError("a substantive case was assigned the boundary-only role")

    boundary = projection.boundary_and_outcome
    if boundary.selection_outcome_consistency == "confirmed" and (
        boundary.outcome_classification != case.provisional_outcome
    ):
        raise FullCaseProjectionContractError("confirmed outcome conflicts with selected-case outcome")
    return projection


def load_projection_file(path: Path) -> FullCaseComparativeProjection:
    """Load one terminal projection and reject preliminary traces explicitly."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    schema_version = payload.get("schema_version") if isinstance(payload, dict) else None
    if schema_version != "full-case-comparative-projection/v1":
        if schema_version == "revolution-case-trace/v1":
            raise FullCaseProjectionContractError(
                "terminal comparison requires FullCaseComparativeProjection/v1; "
                "preliminary CaseTrace/v1 is not a completed input"
            )
        raise FullCaseProjectionContractError(
            "terminal comparison input is not FullCaseComparativeProjection/v1"
        )
    projection = FullCaseComparativeProjection.model_validate(payload)
    if projection.projection_status != "accepted":
        raise FullCaseProjectionContractError(
            "terminal comparison cannot load an unaudited proposed projection"
        )
    return projection


def materialize_terminal_projection_set(
    *,
    study: RevolutionNCaseStudy,
    projections: list[FullCaseComparativeProjection],
    sources: dict[str, FullCaseComparativeSourceCatalog],
) -> TerminalProjectionSet:
    """Validate and bind the exact ten completed projections for comparison."""

    expected_case_ids = {item.case_id for item in study.cases}
    projection_case_ids = [item.case_id for item in projections]
    if len(projection_case_ids) != len(set(projection_case_ids)):
        raise FullCaseProjectionContractError("terminal input repeats a case projection")
    if set(projection_case_ids) != expected_case_ids or len(projections) != 10:
        raise FullCaseProjectionContractError("terminal comparison requires all ten case projections")
    if set(sources) != expected_case_ids:
        raise FullCaseProjectionContractError("terminal source catalogs must cover all ten cases")

    validated: list[FullCaseComparativeProjection] = []
    for projection in projections:
        if projection.projection_status != "accepted":
            raise FullCaseProjectionContractError(
                "terminal comparison requires separately audited projections"
            )
        validate_projection_against_source(projection, source=sources[projection.case_id])
        validate_projection_against_study(projection, study=study)
        if projection.boundary_and_outcome.selection_outcome_consistency != "confirmed":
            raise FullCaseProjectionContractError(
                "terminal comparison requires reviewed outcome consistency for every case"
            )
        if any(item.disposition == "not_eligible" for item in projection.block_eligibility):
            raise FullCaseProjectionContractError(
                "terminal comparison cannot consume an unresolved block-eligibility failure"
            )
        validated.append(projection)

    protocol_ids = {item.protocol_sha256 for item in validated}
    if len(protocol_ids) != 1:
        raise FullCaseProjectionContractError("terminal projections use different protocol revisions")
    protocol_sha256 = next(iter(protocol_ids))
    if protocol_sha256 != ACCEPTED_COMPARATIVE_PROTOCOL_SHA256:
        raise FullCaseProjectionContractError("terminal projections do not bind the accepted protocol")
    return TerminalProjectionSet(
        schema_version="revolution-terminal-projection-set/v1",
        ncase_study_semantic_sha256=sha256_json(study),
        protocol_sha256=protocol_sha256,
        projection_semantic_sha256s={
            item.case_id: sha256_json(item) for item in validated
        },
        projections=validated,
    )


def _registry_data_path(data_root: Path, data_uri: str) -> Path:
    path = (data_root / data_uri.removeprefix("data://")).resolve()
    if data_root.resolve() not in path.parents:
        raise FullCaseProjectionContractError("terminal projection URI escapes data root")
    return path


def _require_registry_file(path: Path, expected_sha256: str) -> None:
    try:
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise FullCaseProjectionContractError(
            f"cannot read terminal projection input: {path}"
        ) from exc
    if actual != expected_sha256:
        raise FullCaseProjectionContractError(
            f"terminal projection input file digest drift: {path}"
        )


def load_terminal_projection_registry(
    *, registry_path: Path, data_root: Path
) -> tuple[
    TerminalProjectionInputRegistry,
    RevolutionNCaseStudy,
    dict[str, FullCaseComparativeSourceCatalog],
    TerminalProjectionSet,
]:
    """Load and fully validate the exact ten accepted projection inputs."""

    registry = TerminalProjectionInputRegistry.model_validate_json(
        registry_path.read_text(encoding="utf-8")
    )
    study_path = _registry_data_path(data_root, registry.ncase_study_data_uri)
    _require_registry_file(study_path, registry.ncase_study_file_sha256)
    study = RevolutionNCaseStudy.model_validate_json(
        study_path.read_text(encoding="utf-8")
    )
    projections_by_case: dict[str, FullCaseComparativeProjection] = {}
    sources: dict[str, FullCaseComparativeSourceCatalog] = {}
    for item in registry.cases:
        projection_path = _registry_data_path(data_root, item.projection_data_uri)
        source_path = _registry_data_path(data_root, item.source_catalog_data_uri)
        _require_registry_file(projection_path, item.projection_file_sha256)
        _require_registry_file(source_path, item.source_catalog_file_sha256)
        projection = load_projection_file(projection_path)
        source = FullCaseComparativeSourceCatalog.model_validate_json(
            source_path.read_text(encoding="utf-8")
        )
        if projection.case_id != item.case_id or source.case_id != item.case_id:
            raise FullCaseProjectionContractError(
                f"terminal registry case identity drift: {item.case_id}"
            )
        projections_by_case[item.case_id] = projection
        sources[item.case_id] = source
    terminal = materialize_terminal_projection_set(
        study=study,
        projections=[projections_by_case[item.case_id] for item in study.cases],
        sources=sources,
    )
    return registry, study, sources, terminal
