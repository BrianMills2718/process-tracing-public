"""Versioned provider-free contracts for the ten-case revolution study.

The accepted two-case Plan 038 selection remains unchanged.  This module owns
the successor selection boundary: first construct an outcome-field-blinded
twenty-case packet, then assess eligibility, and only later join outcomes for
theory-relative selection of ten cases.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal, cast, get_args

from llm_client import render_prompt  # type: ignore[import-untyped]
from pydantic import Field, model_validator

from pt.llm import call_llm
from pt.revolution_adjudication import canonical_json
from pt.schemas_study import CaseDefinition, RevolutionCorpusManifest, StrictStudyModel


PREOUTCOME_PROMPT_PATH = (
    Path(__file__).parent / "prompts/revolution_ncase_preoutcome_matrix.yaml"
)
SELECTION_PROMPT_PATH = (
    Path(__file__).parent / "prompts/revolution_ncase_selection.yaml"
)
SELECTION_REPAIR_PROMPT_PATH = (
    Path(__file__).parent / "prompts/revolution_ncase_selection_repair.yaml"
)
MODEL: Literal["openrouter/openai/gpt-5.6-luna"] = (
    "openrouter/openai/gpt-5.6-luna"
)
REASONING_EFFORT: Literal["medium"] = "medium"
INPUT_COST_PER_TOKEN_USD = 0.0000002
OUTPUT_COST_PER_TOKEN_USD = 0.0000012
MAX_RENDERED_PROMPT_CHARS = 180_000
COST_CONTINGENCY_MULTIPLIER = 1.75
AGGREGATE_ADMISSION_CAP_USD = 0.50
ROMANIA_CASE_ID = "case_10ab0a304e6c740a3a19"
MYANMAR_CASE_ID = "case_0dd48cb9920ee1627483"

EligibilityDisposition = Literal[
    "provisionally_eligible",
    "construct_boundary_only",
    "insufficient_information",
    "exclude_scope_mismatch",
]
AssessmentStatus = Literal["supported", "provisional", "unclear", "not_satisfied"]
DimensionStatus = Literal["characterized", "provisional", "unknown", "not_applicable"]
SelectionSlotId = Literal[
    "anchor_pathway",
    "most_similar_opposite_outcome",
    "similar_context_replication",
    "same_polity_temporal_contrast",
    "alternative_path_transformation",
    "most_different_same_outcome",
    "deviant_non_transformation",
    "external_intervention",
    "near_miss",
    "construct_boundary",
]
SelectionTaskId = Literal[
    "preoutcome_matrix",
    "ten_case_selection",
    "selection_repair",
    "selection_review",
]
OUTCOME_RELATIVE_SLOT_REQUIREMENTS: dict[
    SelectionSlotId, Literal["revolutionary_transformation", "non_transformation"]
] = {
    "alternative_path_transformation": "revolutionary_transformation",
    "deviant_non_transformation": "non_transformation",
    "near_miss": "non_transformation",
}


class TenCaseSelectionContractError(ValueError):
    """Raised when the N-case selection design loses its frozen boundary."""


class TheoreticalSelectionSlot(StrictStudyModel):
    slot_id: Literal[
        "anchor_pathway",
        "most_similar_opposite_outcome",
        "similar_context_replication",
        "same_polity_temporal_contrast",
        "alternative_path_transformation",
        "most_different_same_outcome",
        "deviant_non_transformation",
        "external_intervention",
        "near_miss",
        "construct_boundary",
    ]
    purpose: str = Field(min_length=1)


class TargetOutcomeDistribution(StrictStudyModel):
    revolutionary_transformation: Literal[5]
    non_transformation: Literal[5]


class TenCaseSelectionDesign(StrictStudyModel):
    """Frozen methodological contract for selecting ten cases from twenty."""

    schema_version: Literal["revolution-ten-case-selection-design/v2"]
    design_id: Literal["revolution_ten_case_selection_v2"]
    study_id: str = Field(min_length=1)
    status: Literal["frozen_provider_free"]
    research_purpose: str = Field(min_length=1)
    unit_of_analysis: str = Field(min_length=1)
    inferential_use: str = Field(min_length=1)
    eligibility_rules: list[str] = Field(min_length=6)
    preoutcome_dimensions: list[str] = Field(min_length=8)
    selection_stages: list[str] = Field(min_length=5)
    theoretical_slots: list[TheoreticalSelectionSlot] = Field(
        min_length=10, max_length=10
    )
    target_case_count: Literal[10]
    finalist_case_count: Literal[20]
    target_outcome_distribution: TargetOutcomeDistribution
    comparison_blocks: list[str] = Field(min_length=4)
    replacement_rules: list[str] = Field(min_length=4)
    mandatory_review_rejections: list[str] = Field(min_length=6)
    non_claims: list[str] = Field(min_length=6)
    mvp_validation_scope: str = Field(min_length=1)
    deferred_validation: list[str] = Field(min_length=3)

    @model_validator(mode="after")
    def _unique_members(self) -> TenCaseSelectionDesign:
        collections: dict[str, list[str]] = {
            "eligibility rules": self.eligibility_rules,
            "pre-outcome dimensions": self.preoutcome_dimensions,
            "selection stages": self.selection_stages,
            "theoretical slots": [item.slot_id for item in self.theoretical_slots],
            "replacement rules": self.replacement_rules,
            "review rejections": self.mandatory_review_rejections,
            "non-claims": self.non_claims,
            "deferred validation items": self.deferred_validation,
        }
        for label, values in collections.items():
            if len(values) != len(set(values)):
                raise ValueError(f"{label} must be unique")
        return self


class TenCaseFinalistManifest(StrictStudyModel):
    schema_version: Literal["revolution-ten-case-finalists/v2"]
    design_id: Literal["revolution_ten_case_selection_v2"]
    case_ids: list[str] = Field(min_length=20, max_length=20)

    @model_validator(mode="after")
    def _unique_cases(self) -> TenCaseFinalistManifest:
        if len(self.case_ids) != len(set(self.case_ids)):
            raise ValueError("finalist case IDs must be unique")
        return self


class PreOutcomeCandidateCard(StrictStudyModel):
    """Whitelisted candidate identity and custody fields, without outcome prose."""

    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    temporal_start: str = Field(min_length=1)
    temporal_end: str = Field(min_length=1)
    source_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_sources(self) -> PreOutcomeCandidateCard:
        if len(self.source_ids) != len(set(self.source_ids)):
            raise ValueError(f"{self.case_id}: source IDs must be unique")
        return self


class EligibilityContextCard(StrictStudyModel):
    """Reviewed identity/boundary prose exposed separately from outcome fields."""

    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    boundary_rationale: str = Field(min_length=1)
    inclusion_rationale: str = Field(min_length=1)
    declared_overlap_refs: list[str]
    declared_overlap_outside_finalists: bool


class PreOutcomeFinalistPacket(StrictStudyModel):
    """Exact selector input whose schema cannot carry outcome-written fields."""

    schema_version: Literal["revolution-preoutcome-finalist-packet/v2"]
    design_id: Literal["revolution_ten_case_selection_v2"]
    study_id: str = Field(min_length=1)
    design_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    finalist_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    case_inventory_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    corpus_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    field_blinding_statement: str = Field(min_length=1)
    identity_visibility_limitation: str = Field(min_length=1)
    candidates: list[PreOutcomeCandidateCard] = Field(min_length=20, max_length=20)

    @model_validator(mode="after")
    def _unique_candidates(self) -> PreOutcomeFinalistPacket:
        ids = [item.case_id for item in self.candidates]
        refs = [item.selection_ref for item in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("pre-outcome packet repeats case IDs")
        if len(refs) != len(set(refs)):
            raise ValueError("pre-outcome packet repeats selection references")
        return self


class EligibilityCriterionAssessment(StrictStudyModel):
    criterion_index: int = Field(ge=1, le=6)
    status: AssessmentStatus
    rationale: str = Field(min_length=1)
    verification_need: str = Field(min_length=1)


class PreOutcomeDimensionAssessment(StrictStudyModel):
    dimension: str = Field(min_length=1)
    status: DimensionStatus
    assessment: str = Field(min_length=1)
    verification_need: str = Field(min_length=1)


class PreOutcomeCaseAssessment(StrictStudyModel):
    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    eligibility_disposition: EligibilityDisposition
    eligibility: list[EligibilityCriterionAssessment] = Field(
        min_length=6, max_length=6
    )
    dimensions: list[PreOutcomeDimensionAssessment] = Field(
        min_length=10, max_length=10
    )
    plausible_dependence_refs: list[str]
    dependence_rationale: str = Field(min_length=1)
    source_opportunity_risks: list[str] = Field(min_length=1)
    external_orientation_used: list[str]
    selection_relevance: str = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_assessment(self) -> PreOutcomeCaseAssessment:
        criterion_indexes = [item.criterion_index for item in self.eligibility]
        if sorted(criterion_indexes) != list(range(1, 7)):
            raise ValueError("eligibility criteria must cover indexes 1-6 exactly")
        dimensions = [item.dimension for item in self.dimensions]
        if len(dimensions) != len(set(dimensions)):
            raise ValueError("pre-outcome dimensions must be unique per case")
        if self.selection_ref in self.plausible_dependence_refs:
            raise ValueError("a case cannot be dependent on itself")
        if len(self.plausible_dependence_refs) != len(
            set(self.plausible_dependence_refs)
        ):
            raise ValueError("plausible dependence references must be unique")
        return self


class PreOutcomeSelectionMatrix(StrictStudyModel):
    schema_version: Literal["revolution-preoutcome-selection-matrix/v2"]
    finalist_packet_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assessment_status: Literal["semantic_proposal"]
    cases: list[PreOutcomeCaseAssessment] = Field(min_length=20, max_length=20)
    cross_case_dependence_notes: list[str] = Field(min_length=1)
    matrix_limitations: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_case_assessments(self) -> PreOutcomeSelectionMatrix:
        refs = [item.selection_ref for item in self.cases]
        if len(refs) != len(set(refs)):
            raise ValueError("pre-outcome matrix repeats finalist references")
        return self


class SelectionSlotAssignment(StrictStudyModel):
    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    slot_ids: list[SelectionSlotId] = Field(min_length=1)
    rationale: str = Field(min_length=1)
    verification_needs: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_slots(self) -> SelectionSlotAssignment:
        if len(self.slot_ids) != len(set(self.slot_ids)):
            raise ValueError("selection slots must be unique per case")
        return self


class ReserveAssignment(StrictStudyModel):
    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    rank: int = Field(ge=1, le=10)
    replaceable_slot_ids: list[SelectionSlotId] = Field(min_length=1)
    rationale: str = Field(min_length=1)


class FocusedComparisonBlock(StrictStudyModel):
    block_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    question: str = Field(min_length=1)
    case_refs: list[str] = Field(min_length=2, max_length=5)
    rationale: str = Field(min_length=1)
    dependence_risks: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_block_cases(self) -> FocusedComparisonBlock:
        if len(self.case_refs) != len(set(self.case_refs)):
            raise ValueError("comparison block repeats case references")
        return self


class CaseDependenceEdge(StrictStudyModel):
    left_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    right_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    relationship: Literal[
        "same_polity_history",
        "diffusion_or_emulation",
        "shared_war_or_intervention",
        "shared_organization_or_actor",
        "source_or_historiographic_dependence",
        "other_plausible_dependence",
    ]
    implication: str = Field(min_length=1)

    @model_validator(mode="after")
    def _canonical_distinct_pair(self) -> CaseDependenceEdge:
        if self.left_ref == self.right_ref:
            raise ValueError("dependence edge requires two cases")
        if self.left_ref > self.right_ref:
            left, right = self.right_ref, self.left_ref
            object.__setattr__(self, "left_ref", left)
            object.__setattr__(self, "right_ref", right)
        return self


class HypothesisPartitionSensitivity(StrictStudyModel):
    explanation_family: str = Field(min_length=1)
    split_variants: list[str] = Field(min_length=2)
    stable_parent_claim: str = Field(min_length=1)
    sensitivity_risk: str = Field(min_length=1)


class TenCaseSelectionProposal(StrictStudyModel):
    schema_version: Literal["revolution-ten-case-selection-proposal/v2"]
    preoutcome_matrix_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    selection_question: str = Field(min_length=1)
    selected: list[SelectionSlotAssignment] = Field(min_length=10, max_length=10)
    reserves: list[ReserveAssignment] = Field(min_length=10, max_length=10)
    comparison_blocks: list[FocusedComparisonBlock] = Field(min_length=3)
    dependence_edges: list[CaseDependenceEdge] = Field(min_length=1)
    partition_sensitivity: list[HypothesisPartitionSensitivity] = Field(min_length=2)
    set_rationale: str = Field(min_length=1)
    selection_limitations: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _complete_twenty_case_disposition(self) -> TenCaseSelectionProposal:
        selected = [item.selection_ref for item in self.selected]
        reserves = [item.selection_ref for item in self.reserves]
        if len(selected) != len(set(selected)):
            raise ValueError("selected case references must be unique")
        if len(reserves) != len(set(reserves)):
            raise ValueError("reserve case references must be unique")
        if set(selected) & set(reserves):
            raise ValueError("selected and reserve cases must be disjoint")
        if sorted(item.rank for item in self.reserves) != list(range(1, 11)):
            raise ValueError("reserve ranks must cover 1-10 exactly")
        block_ids = [item.block_id for item in self.comparison_blocks]
        if len(block_ids) != len(set(block_ids)):
            raise ValueError("comparison block IDs must be unique")
        observed_edges = {
            (item.left_ref, item.right_ref) for item in self.dependence_edges
        }
        if len(observed_edges) != len(self.dependence_edges):
            raise ValueError("dependence edges must be unique")
        return self


SelectionAuditCheck = Literal[
    "outcome_driven_eligibility",
    "fame_or_source_convenience",
    "post_hoc_theory",
    "dependence_and_diffusion",
    "construct_and_unit_drift",
    "partition_sensitivity",
    "claim_overreach",
]


class SelectionAuditFinding(StrictStudyModel):
    check: SelectionAuditCheck
    status: Literal["pass", "fail"]
    finding: str = Field(min_length=1)
    affected_case_refs: list[str]


class TenCaseSelectionReview(StrictStudyModel):
    schema_version: Literal["revolution-ten-case-selection-review/v2"]
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    disposition: Literal["accepted", "accepted_with_corrections", "rejected"]
    findings: list[SelectionAuditFinding] = Field(min_length=7, max_length=7)
    review_rationale: str = Field(min_length=1)
    corrected_proposal: TenCaseSelectionProposal | None = None

    @model_validator(mode="after")
    def _complete_review(self) -> TenCaseSelectionReview:
        expected = set(get_args(SelectionAuditCheck))
        observed = {item.check for item in self.findings}
        if observed != expected or len(observed) != len(self.findings):
            raise ValueError("selection review must cover every audit check exactly")
        if self.disposition == "accepted_with_corrections":
            if self.corrected_proposal is None:
                raise ValueError("accepted_with_corrections requires a proposal")
        elif self.corrected_proposal is not None:
            raise ValueError("only accepted_with_corrections may include a proposal")
        if self.disposition == "accepted" and any(
            item.status == "fail" for item in self.findings
        ):
            raise ValueError("accepted review cannot retain failed checks")
        return self


class MaterializedTenCaseAssignment(StrictStudyModel):
    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    provisional_outcome: Literal[
        "revolutionary_transformation", "non_transformation"
    ]
    slot_ids: list[SelectionSlotId] = Field(min_length=1)
    rationale: str = Field(min_length=1)
    verification_needs: list[str] = Field(min_length=1)


class MaterializedReserveAssignment(StrictStudyModel):
    selection_ref: str = Field(pattern=r"^finalist_[0-9]{2}$")
    case_id: str = Field(pattern=r"^case_[a-z0-9]+$")
    episode_name: str = Field(min_length=1)
    provisional_outcome: Literal[
        "revolutionary_transformation", "non_transformation", "indeterminate"
    ]
    rank: int = Field(ge=1, le=10)
    replaceable_slot_ids: list[SelectionSlotId] = Field(min_length=1)
    rationale: str = Field(min_length=1)


class AcceptedTenCaseSelectedSet(StrictStudyModel):
    schema_version: Literal["revolution-ten-case-selected-set/v2"]
    study_id: str = Field(min_length=1)
    design_id: Literal["revolution_ten_case_selection_v2"]
    design_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    finalist_packet_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    preoutcome_matrix_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    producer_proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    effective_proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model: Literal["openrouter/openai/gpt-5.6-luna"]
    reasoning_effort: Literal["medium"]
    selected: list[MaterializedTenCaseAssignment] = Field(
        min_length=10, max_length=10
    )
    reserves: list[MaterializedReserveAssignment] = Field(
        min_length=10, max_length=10
    )
    comparison_blocks: list[FocusedComparisonBlock] = Field(min_length=3)
    dependence_edges: list[CaseDependenceEdge] = Field(min_length=1)
    partition_sensitivity: list[HypothesisPartitionSensitivity] = Field(min_length=2)
    selection_limitations: list[str] = Field(min_length=1)
    non_claims: list[str] = Field(min_length=1)
    source_readiness: Literal["requires_source_development"]
    lifecycle: Literal["selected"]

    @model_validator(mode="after")
    def _coherent_selected_set(self) -> AcceptedTenCaseSelectedSet:
        selected_ids = [item.case_id for item in self.selected]
        reserve_ids = [item.case_id for item in self.reserves]
        if len(selected_ids) != len(set(selected_ids)):
            raise ValueError("materialized selected case IDs must be unique")
        if len(reserve_ids) != len(set(reserve_ids)):
            raise ValueError("materialized reserve case IDs must be unique")
        if set(selected_ids) & set(reserve_ids):
            raise ValueError("materialized selected and reserve cases overlap")
        outcomes = [item.provisional_outcome for item in self.selected]
        if outcomes.count("revolutionary_transformation") != 5:
            raise ValueError("materialized set requires five transformations")
        if outcomes.count("non_transformation") != 5:
            raise ValueError("materialized set requires five non-transformations")
        if not {ROMANIA_CASE_ID, MYANMAR_CASE_ID}.issubset(selected_ids):
            raise ValueError("materialized set must retain both anchor cases")
        return self


def sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def artifact_sha256(value: StrictStudyModel | Mapping[str, Any]) -> str:
    payload = (
        value.model_dump(mode="json")
        if isinstance(value, StrictStudyModel)
        else value
    )
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def load_ten_case_selection_design(path: Path) -> TenCaseSelectionDesign:
    try:
        return TenCaseSelectionDesign.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise TenCaseSelectionContractError(
            f"invalid ten-case selection design: {path}"
        ) from exc


def load_ten_case_finalists(path: Path) -> TenCaseFinalistManifest:
    try:
        return TenCaseFinalistManifest.model_validate_json(
            path.read_text(encoding="utf-8")
        )
    except (OSError, ValueError) as exc:
        raise TenCaseSelectionContractError(
            f"invalid ten-case finalist manifest: {path}"
        ) from exc


def build_preoutcome_finalist_packet(
    *,
    design: TenCaseSelectionDesign,
    finalists: TenCaseFinalistManifest,
    cases: Sequence[CaseDefinition],
    corpus_manifest: RevolutionCorpusManifest,
    design_sha256: str,
    finalist_manifest_sha256: str,
    case_inventory_sha256: str,
    corpus_manifest_sha256: str,
) -> PreOutcomeFinalistPacket:
    """Project finalist identities through an outcome-free structural whitelist."""

    if finalists.design_id != design.design_id:
        raise TenCaseSelectionContractError("finalist manifest design ID mismatch")
    by_case_id = {item.case_id: item for item in cases}
    missing = sorted(set(finalists.case_ids) - set(by_case_id))
    if missing:
        raise TenCaseSelectionContractError(
            f"finalists missing from case inventory: {missing}"
        )
    known_source_ids = {item.source_id for item in corpus_manifest.sources}
    cards: list[PreOutcomeCandidateCard] = []
    for index, case_id in enumerate(finalists.case_ids, start=1):
        case = by_case_id[case_id]
        unknown_sources = sorted(set(case.source_ids) - known_source_ids)
        if unknown_sources:
            raise TenCaseSelectionContractError(
                f"{case_id}: unknown source IDs {unknown_sources}"
            )
        cards.append(
            PreOutcomeCandidateCard(
                selection_ref=f"finalist_{index:02d}",
                case_id=case.case_id,
                episode_name=case.episode_name,
                temporal_start=case.temporal_start,
                temporal_end=case.temporal_end,
                source_ids=case.source_ids,
            )
        )
    return PreOutcomeFinalistPacket(
        schema_version="revolution-preoutcome-finalist-packet/v2",
        design_id=design.design_id,
        study_id=design.study_id,
        design_sha256=design_sha256,
        finalist_manifest_sha256=finalist_manifest_sha256,
        case_inventory_sha256=case_inventory_sha256,
        corpus_manifest_sha256=corpus_manifest_sha256,
        field_blinding_statement=(
            "Candidate cards omit provisional outcome, outcome rationale, outcome "
            "uncertainty, boundary rationale, inclusion rationale, overlap judgments, "
            "selection eligibility, and selection roles."
        ),
        identity_visibility_limitation=(
            "Episode names and dates remain visible for historically meaningful "
            "eligibility review, so this is outcome-field blinding rather than "
            "protection from model background knowledge or fame contamination."
        ),
        candidates=cards,
    )


def preoutcome_selector_payload(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    cases: Sequence[CaseDefinition],
) -> dict[str, Any]:
    """Return the eligibility-first contract without explicit outcome fields."""

    packet_payload = packet.model_dump(mode="json")
    packet_payload["candidates"] = [
        {key: value for key, value in candidate.items() if key != "case_id"}
        for candidate in packet_payload["candidates"]
    ]
    case_by_id = {item.case_id: item for item in cases}
    ref_by_case_id = {item.case_id: item.selection_ref for item in packet.candidates}
    eligibility_context = []
    for candidate in packet.candidates:
        case = case_by_id.get(candidate.case_id)
        if case is None:
            raise TenCaseSelectionContractError(
                f"missing eligibility context for {candidate.case_id}"
            )
        overlap_refs = [
            ref_by_case_id[item]
            for item in case.overlaps_case_ids
            if item in ref_by_case_id
        ]
        eligibility_context.append(
            EligibilityContextCard(
                selection_ref=candidate.selection_ref,
                boundary_rationale=case.boundary_rationale,
                inclusion_rationale=case.inclusion_rationale,
                declared_overlap_refs=overlap_refs,
                declared_overlap_outside_finalists=any(
                    item not in ref_by_case_id for item in case.overlaps_case_ids
                ),
            ).model_dump(mode="json")
        )
    return {
        "schema_version": "revolution-preoutcome-selector-input/v2",
        "research_purpose": design.research_purpose,
        "unit_of_analysis": design.unit_of_analysis,
        "eligibility_rules": design.eligibility_rules,
        "preoutcome_dimensions": design.preoutcome_dimensions,
        "mandatory_review_rejections": design.mandatory_review_rejections,
        "non_claims": design.non_claims,
        "eligibility_context_exposure": (
            "Reviewed boundary and inclusion rationales may describe endpoints or "
            "repeat discovery-level outcome language. They support unit and identity "
            "review but do not create actual outcome blinding."
        ),
        "eligibility_context": eligibility_context,
        "finalist_packet": packet_payload,
    }


def assert_preoutcome_payload_shape(payload: Mapping[str, Any]) -> None:
    """Fail closed if an outcome-written inventory field enters selector transport."""

    expected_top_level = {
        "schema_version",
        "research_purpose",
        "unit_of_analysis",
        "eligibility_rules",
        "preoutcome_dimensions",
        "mandatory_review_rejections",
        "non_claims",
        "eligibility_context_exposure",
        "eligibility_context",
        "finalist_packet",
    }
    if set(payload) != expected_top_level:
        raise TenCaseSelectionContractError(
            "pre-outcome selector top-level schema drift"
        )
    packet = payload.get("finalist_packet")
    if not isinstance(packet, dict):
        raise TenCaseSelectionContractError(
            "pre-outcome selector lacks finalist packet"
        )
    candidate_keys = {
        "selection_ref",
        "episode_name",
        "temporal_start",
        "temporal_end",
        "source_ids",
    }
    candidates = packet.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 20:
        raise TenCaseSelectionContractError(
            "pre-outcome selector requires 20 candidates"
        )
    for candidate in candidates:
        if not isinstance(candidate, dict) or set(candidate) != candidate_keys:
            raise TenCaseSelectionContractError(
                "candidate transport contains a non-whitelisted field"
            )
    context = payload.get("eligibility_context")
    if not isinstance(context, list) or len(context) != 20:
        raise TenCaseSelectionContractError(
            "eligibility context must cover twenty candidates"
        )
    context_keys = {
        "selection_ref",
        "boundary_rationale",
        "inclusion_rationale",
        "declared_overlap_refs",
        "declared_overlap_outside_finalists",
    }
    if any(not isinstance(item, dict) or set(item) != context_keys for item in context):
        raise TenCaseSelectionContractError("eligibility context schema drift")
    if {item["selection_ref"] for item in context} != {
        item["selection_ref"] for item in candidates
    }:
        raise TenCaseSelectionContractError(
            "eligibility context references differ from finalist packet"
        )


def validate_preoutcome_matrix(
    matrix: PreOutcomeSelectionMatrix,
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
) -> None:
    if matrix.finalist_packet_sha256 != artifact_sha256(packet):
        raise TenCaseSelectionContractError("pre-outcome matrix packet hash mismatch")
    expected_refs = {item.selection_ref for item in packet.candidates}
    observed_refs = {item.selection_ref for item in matrix.cases}
    if observed_refs != expected_refs:
        raise TenCaseSelectionContractError(
            "pre-outcome matrix must assess every finalist exactly once"
        )
    expected_dimensions = set(design.preoutcome_dimensions)
    for case in matrix.cases:
        observed_dimensions = {item.dimension for item in case.dimensions}
        if observed_dimensions != expected_dimensions:
            raise TenCaseSelectionContractError(
                f"{case.selection_ref}: dimension coverage differs from design"
            )
        unknown_dependence = set(case.plausible_dependence_refs) - expected_refs
        if unknown_dependence:
            raise TenCaseSelectionContractError(
                f"{case.selection_ref}: unknown dependence references"
            )


def outcome_join_payload(
    *, packet: PreOutcomeFinalistPacket, cases: Sequence[CaseDefinition]
) -> list[dict[str, str]]:
    """Join only the frozen outcome label after the matrix has been hash-bound."""

    by_id = {item.case_id: item for item in cases}
    joined = []
    for candidate in packet.candidates:
        case = by_id.get(candidate.case_id)
        if case is None:
            raise TenCaseSelectionContractError(
                f"missing outcome case {candidate.case_id}"
            )
        joined.append(
            {
                "selection_ref": candidate.selection_ref,
                "provisional_outcome": case.provisional_outcome,
            }
        )
    return joined


def validate_ten_case_selection(
    proposal: TenCaseSelectionProposal,
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
) -> None:
    validate_preoutcome_matrix(matrix, design=design, packet=packet)
    if proposal.preoutcome_matrix_sha256 != artifact_sha256(matrix):
        raise TenCaseSelectionContractError("selection matrix hash mismatch")
    expected_refs = {item.selection_ref for item in packet.candidates}
    selected_refs = {item.selection_ref for item in proposal.selected}
    reserve_refs = {item.selection_ref for item in proposal.reserves}
    if selected_refs | reserve_refs != expected_refs:
        raise TenCaseSelectionContractError(
            "selected and reserve cases must disposition all twenty finalists"
        )
    assessment_by_ref = {item.selection_ref: item for item in matrix.cases}
    prohibited = {"insufficient_information", "exclude_scope_mismatch"}
    invalid = {
        ref: assessment_by_ref[ref].eligibility_disposition
        for ref in selected_refs
        if assessment_by_ref[ref].eligibility_disposition in prohibited
    }
    if invalid:
        raise TenCaseSelectionContractError(
            f"selection includes cases that failed eligibility: {invalid}"
        )
    construct_boundary_refs = {
        ref
        for ref in selected_refs
        if assessment_by_ref[ref].eligibility_disposition
        == "construct_boundary_only"
    }
    if len(construct_boundary_refs) > 2:
        raise TenCaseSelectionContractError(
            "selection includes more than two construct-boundary cases"
        )
    assigned_construct_boundaries = {
        item.selection_ref
        for item in proposal.selected
        if "construct_boundary" in item.slot_ids
    }
    if not construct_boundary_refs.issubset(assigned_construct_boundaries):
        raise TenCaseSelectionContractError(
            "construct-boundary-only cases must retain that theoretical slot"
        )
    outcome_by_ref = {
        str(item["selection_ref"]): str(item["provisional_outcome"])
        for item in outcomes
    }
    if set(outcome_by_ref) != expected_refs:
        raise TenCaseSelectionContractError("outcome join must cover every finalist")
    observed_distribution = {
        "revolutionary_transformation": sum(
            outcome_by_ref[ref] == "revolutionary_transformation"
            for ref in selected_refs
        ),
        "non_transformation": sum(
            outcome_by_ref[ref] == "non_transformation" for ref in selected_refs
        ),
    }
    if observed_distribution != design.target_outcome_distribution.model_dump():
        raise TenCaseSelectionContractError(
            f"selection outcome distribution mismatch: {observed_distribution}"
        )
    incompatible_roles = {
        item.selection_ref: [
            slot
            for slot in item.slot_ids
            if slot in OUTCOME_RELATIVE_SLOT_REQUIREMENTS
            and OUTCOME_RELATIVE_SLOT_REQUIREMENTS[slot]
            != outcome_by_ref[item.selection_ref]
        ]
        for item in proposal.selected
    }
    incompatible_roles = {
        ref: slots for ref, slots in incompatible_roles.items() if slots
    }
    if incompatible_roles:
        raise TenCaseSelectionContractError(
            f"selection assigns outcome-incompatible theoretical roles: "
            f"{incompatible_roles}"
        )
    ref_by_case_id = {item.case_id: item.selection_ref for item in packet.candidates}
    required_anchors = {
        ref_by_case_id[ROMANIA_CASE_ID],
        ref_by_case_id[MYANMAR_CASE_ID],
    }
    if not required_anchors.issubset(selected_refs):
        raise TenCaseSelectionContractError("selection drops a stable anchor case")
    observed_slots = {
        slot for item in proposal.selected for slot in item.slot_ids
    }
    expected_slots = {item.slot_id for item in design.theoretical_slots}
    if observed_slots != expected_slots:
        raise TenCaseSelectionContractError(
            "selected cases must cover every frozen theoretical slot"
        )
    block_refs = {
        ref for block in proposal.comparison_blocks for ref in block.case_refs
    }
    if block_refs != selected_refs:
        raise TenCaseSelectionContractError(
            "focused comparison blocks must cover only and all selected cases"
        )
    edge_refs = {
        ref
        for edge in proposal.dependence_edges
        for ref in (edge.left_ref, edge.right_ref)
    }
    if not edge_refs.issubset(selected_refs):
        raise TenCaseSelectionContractError(
            "dependence edges must reference selected cases only"
        )
    observed_edge_pairs = {
        tuple(sorted((edge.left_ref, edge.right_ref)))
        for edge in proposal.dependence_edges
    }
    required_edge_pairs = {
        tuple(sorted((case.selection_ref, related_ref)))
        for case in matrix.cases
        if case.selection_ref in selected_refs
        for related_ref in case.plausible_dependence_refs
        if related_ref in selected_refs
    }
    if not required_edge_pairs.issubset(observed_edge_pairs):
        raise TenCaseSelectionContractError(
            "selection omits a matrix-declared dependence among selected cases"
        )


def compile_selected_dependence_graph(
    proposal: TenCaseSelectionProposal,
    *,
    matrix: PreOutcomeSelectionMatrix,
) -> tuple[TenCaseSelectionProposal, dict[str, Any]]:
    """Close the selected-case graph over dependence already declared in the matrix.

    This compiler does not infer new dependence. It removes graph edges whose
    endpoint is not selected and transports any missing selected-pair relation
    already declared by the eligibility-first matrix. The generic relationship
    label preserves uncertainty when the matrix did not type the relation.
    """

    selected_refs = {item.selection_ref for item in proposal.selected}
    retained = [
        edge
        for edge in proposal.dependence_edges
        if {edge.left_ref, edge.right_ref}.issubset(selected_refs)
    ]
    retained_pairs = {
        tuple(sorted((edge.left_ref, edge.right_ref))) for edge in retained
    }
    matrix_by_ref = {item.selection_ref: item for item in matrix.cases}
    required_pairs = {
        tuple(sorted((item.selection_ref, related_ref)))
        for item in matrix.cases
        if item.selection_ref in selected_refs
        for related_ref in item.plausible_dependence_refs
        if related_ref in selected_refs
    }
    added: list[CaseDependenceEdge] = []
    for left_ref, right_ref in sorted(required_pairs - retained_pairs):
        declaring_rationales = [
            item.dependence_rationale
            for item in (matrix_by_ref[left_ref], matrix_by_ref[right_ref])
            if (
                right_ref in item.plausible_dependence_refs
                or left_ref in item.plausible_dependence_refs
            )
        ]
        added.append(
            CaseDependenceEdge(
                left_ref=left_ref,
                right_ref=right_ref,
                relationship="other_plausible_dependence",
                implication=(
                    "Compiler-preserved eligibility-matrix dependence: "
                    + " ".join(declaring_rationales)
                    + " The relationship subtype and evidentiary basis require "
                    "source development; do not count this pair as independent."
                ),
            )
        )
    compiled = proposal.model_copy(update={"dependence_edges": retained + added})
    receipt = {
        "schema_version": "revolution-selected-dependence-closure/v1",
        "semantic_proposal_sha256": artifact_sha256(proposal),
        "matrix_sha256": artifact_sha256(matrix),
        "compiled_proposal_sha256": artifact_sha256(compiled),
        "dropped_nonselected_edges": [
            edge.model_dump(mode="json")
            for edge in proposal.dependence_edges
            if not {edge.left_ref, edge.right_ref}.issubset(selected_refs)
        ],
        "added_matrix_declared_edges": [
            edge.model_dump(mode="json") for edge in added
        ],
        "semantic_nonclaim": (
            "Graph closure transports prior matrix judgments and does not infer "
            "a new dependence relationship or its causal consequences."
        ),
    }
    return compiled, receipt


def compile_outcome_relative_slots(
    proposal: TenCaseSelectionProposal,
    *,
    outcomes: Sequence[Mapping[str, str]],
) -> tuple[TenCaseSelectionProposal, dict[str, Any]]:
    """Remove only redundant role labels contradicted by supplied outcomes."""

    outcome_by_ref = {
        str(item["selection_ref"]): str(item["provisional_outcome"])
        for item in outcomes
    }
    removals: list[dict[str, str]] = []
    assignments: list[SelectionSlotAssignment] = []
    for item in proposal.selected:
        retained_slots: list[SelectionSlotId] = []
        for slot in item.slot_ids:
            required_outcome = OUTCOME_RELATIVE_SLOT_REQUIREMENTS.get(slot)
            if (
                required_outcome is not None
                and outcome_by_ref.get(item.selection_ref) != required_outcome
            ):
                removals.append(
                    {
                        "selection_ref": item.selection_ref,
                        "removed_slot_id": slot,
                        "observed_outcome": outcome_by_ref.get(
                            item.selection_ref, "missing"
                        ),
                        "required_outcome": required_outcome,
                    }
                )
            else:
                retained_slots.append(slot)
        if not retained_slots:
            raise TenCaseSelectionContractError(
                f"outcome-role closure would leave {item.selection_ref} without a role"
            )
        assignments.append(item.model_copy(update={"slot_ids": retained_slots}))
    compiled = proposal.model_copy(update={"selected": assignments})
    receipt = {
        "schema_version": "revolution-outcome-relative-slot-closure/v1",
        "semantic_proposal_sha256": artifact_sha256(proposal),
        "compiled_proposal_sha256": artifact_sha256(compiled),
        "removed_outcome_incompatible_roles": removals,
        "semantic_nonclaim": (
            "Role closure removes labels contradicted by the supplied provisional "
            "outcome; it does not recode outcomes or assign a new role."
        ),
    }
    return compiled, receipt


def validate_reference_status_language(proposal: TenCaseSelectionProposal) -> None:
    """Reject explicit selected/reserve labels contradicted by proposal membership."""

    selected_refs = {item.selection_ref for item in proposal.selected}
    reserve_refs = {item.selection_ref for item in proposal.reserves}
    text = json.dumps(proposal.model_dump(mode="json"), ensure_ascii=False)
    reserve_mentions = set(
        re.findall(r"\breserve(?:\s+case)?\s+(finalist_[0-9]{2})\b", text, re.I)
    )
    selected_mentions = set(
        re.findall(r"\bselected(?:\s+case)?\s+(finalist_[0-9]{2})\b", text, re.I)
    )
    contradictions = {
        "selected_cases_called_reserves": sorted(reserve_mentions & selected_refs),
        "reserve_cases_called_selected": sorted(selected_mentions & reserve_refs),
    }
    contradictions = {key: value for key, value in contradictions.items() if value}
    if contradictions:
        raise TenCaseSelectionContractError(
            f"proposal prose contradicts selected/reserve membership: {contradictions}"
        )


def validate_ten_case_selection_review(
    review: TenCaseSelectionReview,
    *,
    proposal: TenCaseSelectionProposal,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
) -> None:
    if review.proposal_sha256 != artifact_sha256(proposal):
        raise TenCaseSelectionContractError("selection review proposal hash mismatch")
    if review.corrected_proposal is not None:
        validate_ten_case_selection(
            review.corrected_proposal,
            design=design,
            packet=packet,
            matrix=matrix,
            outcomes=outcomes,
        )
    effective = review.corrected_proposal or proposal
    validate_reference_status_language(effective)


SELECTION_SYSTEM_PROMPT = (
    "You are a comparative-historical political scientist working at a bounded "
    "research-design stage. Return valid JSON matching the response schema exactly. "
    "Separate source-grounded information from background orientation, preserve "
    "uncertainty, and do not claim representativeness, independence, causal proof, "
    "source adequacy, or historical truth from discovery-level material."
)


def run_preoutcome_matrix(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    cases: Sequence[CaseDefinition],
    trace_id: str,
) -> tuple[PreOutcomeSelectionMatrix, str]:
    prompt = render_preoutcome_matrix_prompt(
        design=design, packet=packet, cases=cases
    )
    matrix = call_llm(
        prompt,
        PreOutcomeSelectionMatrix,
        task="process_tracing.revolution_ncase_preoutcome_matrix",
        trace_id=trace_id,
        model=MODEL,
        temperature=0.1,
        max_tokens=20_000,
        system=SELECTION_SYSTEM_PROMPT,
    ).model_copy(update={"finalist_packet_sha256": artifact_sha256(packet)})
    validate_preoutcome_matrix(matrix, design=design, packet=packet)
    return matrix, prompt


def run_ten_case_selection(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
    trace_id: str,
) -> tuple[TenCaseSelectionProposal, str]:
    prompt = render_ten_case_selection_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )
    proposal = call_llm(
        prompt,
        TenCaseSelectionProposal,
        task="process_tracing.revolution_ten_case_selection",
        trace_id=trace_id,
        model=MODEL,
        temperature=0.1,
        max_tokens=20_000,
        system=SELECTION_SYSTEM_PROMPT,
    ).model_copy(update={"preoutcome_matrix_sha256": artifact_sha256(matrix)})
    return proposal, prompt


def run_ten_case_selection_repair(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
    candidate: TenCaseSelectionProposal,
    violation: str,
    trace_id: str,
) -> tuple[TenCaseSelectionProposal, str]:
    prompt = render_ten_case_selection_repair_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
        candidate=candidate,
        violation=violation,
    )
    repaired = call_llm(
        prompt,
        TenCaseSelectionProposal,
        task="process_tracing.revolution_ten_case_selection_repair",
        trace_id=trace_id,
        model=MODEL,
        temperature=0.1,
        max_tokens=20_000,
        system=SELECTION_SYSTEM_PROMPT,
    ).model_copy(update={"preoutcome_matrix_sha256": artifact_sha256(matrix)})
    return repaired, prompt


def run_ten_case_selection_review(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
    proposal: TenCaseSelectionProposal,
    trace_id: str,
) -> tuple[TenCaseSelectionReview, str]:
    prompt = render_ten_case_selection_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
        reviewer=True,
        proposal=proposal,
    )
    review = call_llm(
        prompt,
        TenCaseSelectionReview,
        task="process_tracing.revolution_ten_case_selection_review",
        trace_id=trace_id,
        model=MODEL,
        temperature=0.1,
        max_tokens=16_000,
        system=SELECTION_SYSTEM_PROMPT,
    )
    update: dict[str, Any] = {"proposal_sha256": artifact_sha256(proposal)}
    if review.corrected_proposal is not None:
        update["corrected_proposal"] = review.corrected_proposal.model_copy(
            update={"preoutcome_matrix_sha256": artifact_sha256(matrix)}
        )
    review = review.model_copy(update=update)
    validate_ten_case_selection_review(
        review,
        proposal=proposal,
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )
    return review, prompt


def effective_ten_case_selection(
    proposal: TenCaseSelectionProposal, review: TenCaseSelectionReview
) -> TenCaseSelectionProposal:
    if review.disposition == "accepted":
        return proposal
    if review.disposition == "accepted_with_corrections":
        assert review.corrected_proposal is not None
        return review.corrected_proposal
    raise TenCaseSelectionContractError("separate audit rejected ten-case selection")


def materialize_ten_case_selected_set(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    cases: Sequence[CaseDefinition],
    matrix: PreOutcomeSelectionMatrix,
    producer: TenCaseSelectionProposal,
    review: TenCaseSelectionReview,
    design_sha256: str,
) -> AcceptedTenCaseSelectedSet:
    outcomes = outcome_join_payload(packet=packet, cases=cases)
    effective = effective_ten_case_selection(producer, review)
    validate_ten_case_selection(
        effective,
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )
    cards = {item.selection_ref: item for item in packet.candidates}
    case_by_id = {item.case_id: item for item in cases}
    outcome_by_ref = {
        item["selection_ref"]: item["provisional_outcome"] for item in outcomes
    }
    selected = []
    for selected_assignment in effective.selected:
        card = cards[selected_assignment.selection_ref]
        selected_outcome = outcome_by_ref[selected_assignment.selection_ref]
        if selected_outcome not in {
            "revolutionary_transformation",
            "non_transformation",
        }:
            raise TenCaseSelectionContractError(
                "selected case has a non-directional outcome"
            )
        selected.append(
            MaterializedTenCaseAssignment(
                selection_ref=selected_assignment.selection_ref,
                case_id=card.case_id,
                episode_name=case_by_id[card.case_id].episode_name,
                provisional_outcome=cast(
                    Literal[
                        "revolutionary_transformation", "non_transformation"
                    ],
                    selected_outcome,
                ),
                slot_ids=selected_assignment.slot_ids,
                rationale=selected_assignment.rationale,
                verification_needs=selected_assignment.verification_needs,
            )
        )
    reserves = []
    for reserve_assignment in effective.reserves:
        card = cards[reserve_assignment.selection_ref]
        reserves.append(
            MaterializedReserveAssignment(
                selection_ref=reserve_assignment.selection_ref,
                case_id=card.case_id,
                episode_name=case_by_id[card.case_id].episode_name,
                provisional_outcome=cast(
                    Literal[
                        "revolutionary_transformation",
                        "non_transformation",
                        "indeterminate",
                    ],
                    outcome_by_ref[reserve_assignment.selection_ref],
                ),
                rank=reserve_assignment.rank,
                replaceable_slot_ids=reserve_assignment.replaceable_slot_ids,
                rationale=reserve_assignment.rationale,
            )
        )
    return AcceptedTenCaseSelectedSet(
        schema_version="revolution-ten-case-selected-set/v2",
        study_id=design.study_id,
        design_id=design.design_id,
        design_sha256=design_sha256,
        finalist_packet_sha256=artifact_sha256(packet),
        preoutcome_matrix_sha256=artifact_sha256(matrix),
        producer_proposal_sha256=artifact_sha256(producer),
        effective_proposal_sha256=artifact_sha256(effective),
        review_sha256=artifact_sha256(review),
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        selected=selected,
        reserves=reserves,
        comparison_blocks=effective.comparison_blocks,
        dependence_edges=effective.dependence_edges,
        partition_sensitivity=effective.partition_sensitivity,
        selection_limitations=effective.selection_limitations,
        non_claims=effective.non_claims,
        source_readiness="requires_source_development",
        lifecycle="selected",
    )


def _render_one_user(path: Path, **values: Any) -> str:
    messages = render_prompt(path, **values)
    if len(messages) != 1 or messages[0]["role"] != "user":
        raise TenCaseSelectionContractError(
            f"selection prompt must render one user message: {path}"
        )
    return messages[0]["content"]


def render_preoutcome_matrix_prompt(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    cases: Sequence[CaseDefinition],
) -> str:
    payload = preoutcome_selector_payload(
        design=design, packet=packet, cases=cases
    )
    assert_preoutcome_payload_shape(payload)
    return _render_one_user(
        PREOUTCOME_PROMPT_PATH,
        selector_input_json=json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ),
    )


def render_ten_case_selection_prompt(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
    reviewer: bool = False,
    proposal: TenCaseSelectionProposal | None = None,
) -> str:
    if reviewer != (proposal is not None):
        raise TenCaseSelectionContractError(
            "reviewer mode requires exactly one producer proposal"
        )
    validate_preoutcome_matrix(matrix, design=design, packet=packet)
    mode_instructions = (
        "Audit the producer against every declared rejection condition. Treat "
        "agreement as uninformative unless the reasoning survives the checks. "
        "Cross-check every explicit selected/reserve label against actual membership; "
        "return accepted_with_corrections and a complete corrected proposal when "
        "stale prose contradicts membership."
        if reviewer
        else "Select exactly ten cases and rank the remaining ten as reserves."
    )
    proposal_payload: object = "not supplied in producer mode"
    if proposal is not None:
        proposal_payload = {
            "proposal_sha256": artifact_sha256(proposal),
            "proposal": proposal.model_dump(mode="json"),
        }
    selection_constraints = selection_constraints_payload(
        packet=packet, matrix=matrix, include_audit_guards=reviewer
    )
    return _render_one_user(
        SELECTION_PROMPT_PATH,
        mode_instructions=mode_instructions,
        design_json=json.dumps(
            design.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        matrix_json=json.dumps(
            {
                "matrix_sha256": artifact_sha256(matrix),
                "matrix": matrix.model_dump(mode="json"),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        outcomes_json=json.dumps(
            list(outcomes), ensure_ascii=False, separators=(",", ":")
        ),
        selection_constraints_json=json.dumps(
            selection_constraints,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        proposal_json=json.dumps(
            proposal_payload, ensure_ascii=False, separators=(",", ":")
        ),
    )


def selection_constraints_payload(
    *,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    include_audit_guards: bool = False,
) -> dict[str, Any]:
    matrix_by_ref = {item.selection_ref: item for item in matrix.cases}
    ref_by_case_id = {item.case_id: item.selection_ref for item in packet.candidates}
    payload: dict[str, Any] = {
        "stable_anchor_refs": [
            ref_by_case_id[ROMANIA_CASE_ID],
            ref_by_case_id[MYANMAR_CASE_ID],
        ],
        "provisionally_eligible_refs": sorted(
            ref
            for ref, item in matrix_by_ref.items()
            if item.eligibility_disposition == "provisionally_eligible"
        ),
        "construct_boundary_only_refs": sorted(
            ref
            for ref, item in matrix_by_ref.items()
            if item.eligibility_disposition == "construct_boundary_only"
        ),
        "prohibited_selection_refs": sorted(
            ref
            for ref, item in matrix_by_ref.items()
            if item.eligibility_disposition
            in {"insufficient_information", "exclude_scope_mismatch"}
        ),
        "construct_boundary_rules": (
            "Select at most two construct-boundary-only cases. Every selected "
            "construct-boundary-only case must receive the construct_boundary slot."
        ),
        "dependence_edge_rules": (
            "Every dependence edge endpoint must appear in the selected array. "
            "Discuss dependence involving a reserve in that reserve's rationale; "
            "do not put reserve references in the selected-case dependence graph."
        ),
    }
    if include_audit_guards:
        payload["outcome_relative_slot_rules"] = OUTCOME_RELATIVE_SLOT_REQUIREMENTS
        payload["reference_status_rule"] = (
            "Cross-check every explicit selected/reserve label against membership. "
            "A proposal cannot be accepted unchanged if its prose calls a selected "
            "case a reserve or a reserve case selected."
        )
    return payload


def render_ten_case_selection_repair_prompt(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix,
    outcomes: Sequence[Mapping[str, str]],
    candidate: TenCaseSelectionProposal,
    violation: str,
) -> str:
    """Render one bounded correction; the corrected proposal is revalidated in full."""

    if not violation.strip():
        raise TenCaseSelectionContractError("selection repair requires a violation")
    return _render_one_user(
        SELECTION_REPAIR_PROMPT_PATH,
        violation_json=json.dumps(
            {"deterministic_violation": violation},
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        constraints_json=json.dumps(
            selection_constraints_payload(packet=packet, matrix=matrix),
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        design_json=json.dumps(
            design.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        matrix_json=json.dumps(
            matrix.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        outcomes_json=json.dumps(
            list(outcomes), ensure_ascii=False, separators=(",", ":")
        ),
        candidate_json=json.dumps(
            {
                "candidate_sha256": artifact_sha256(candidate),
                "candidate": candidate.model_dump(mode="json"),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    )


def transport_matrix_for_sizing(
    *, design: TenCaseSelectionDesign, packet: PreOutcomeFinalistPacket
) -> PreOutcomeSelectionMatrix:
    """Build explicit nonsemantic placeholders for dependent-prompt sizing only."""

    cases = []
    for candidate in packet.candidates:
        cases.append(
            PreOutcomeCaseAssessment(
                selection_ref=candidate.selection_ref,
                eligibility_disposition="provisionally_eligible",
                eligibility=[
                    EligibilityCriterionAssessment(
                        criterion_index=index,
                        status="unclear",
                        rationale="Nonsemantic sizing placeholder.",
                        verification_need="Fresh semantic assessment required.",
                    )
                    for index in range(1, 7)
                ],
                dimensions=[
                    PreOutcomeDimensionAssessment(
                        dimension=dimension,
                        status="unknown",
                        assessment="Nonsemantic sizing placeholder.",
                        verification_need="Fresh semantic assessment required.",
                    )
                    for dimension in design.preoutcome_dimensions
                ],
                plausible_dependence_refs=[],
                dependence_rationale="Nonsemantic sizing placeholder.",
                source_opportunity_risks=["Fresh semantic assessment required."],
                external_orientation_used=[],
                selection_relevance="Nonsemantic sizing placeholder.",
            )
        )
    return PreOutcomeSelectionMatrix(
        schema_version="revolution-preoutcome-selection-matrix/v2",
        finalist_packet_sha256=artifact_sha256(packet),
        assessment_status="semantic_proposal",
        cases=cases,
        cross_case_dependence_notes=["Nonsemantic sizing placeholder."],
        matrix_limitations=["Fresh semantic assessment required."],
    )


def transport_proposal_for_sizing(
    *, design: TenCaseSelectionDesign, packet: PreOutcomeFinalistPacket,
    matrix: PreOutcomeSelectionMatrix
) -> TenCaseSelectionProposal:
    """Build a structurally valid, explicitly nonsemantic review-size placeholder."""

    refs = [item.selection_ref for item in packet.candidates]
    slots = [item.slot_id for item in design.theoretical_slots]
    return TenCaseSelectionProposal(
        schema_version="revolution-ten-case-selection-proposal/v2",
        preoutcome_matrix_sha256=artifact_sha256(matrix),
        selection_question="Nonsemantic sizing placeholder.",
        selected=[
            SelectionSlotAssignment(
                selection_ref=ref,
                slot_ids=[slots[index]],
                rationale="Nonsemantic sizing placeholder.",
                verification_needs=["Fresh semantic selection required."],
            )
            for index, ref in enumerate(refs[:10])
        ],
        reserves=[
            ReserveAssignment(
                selection_ref=ref,
                rank=index,
                replaceable_slot_ids=[slots[index - 1]],
                rationale="Nonsemantic sizing placeholder.",
            )
            for index, ref in enumerate(refs[10:], start=1)
        ],
        comparison_blocks=[
            FocusedComparisonBlock(
                block_id="sizing_block_one",
                question="Nonsemantic sizing placeholder.",
                case_refs=refs[:4],
                rationale="Nonsemantic sizing placeholder.",
                dependence_risks=["Fresh semantic selection required."],
            ),
            FocusedComparisonBlock(
                block_id="sizing_block_two",
                question="Nonsemantic sizing placeholder.",
                case_refs=refs[3:7],
                rationale="Nonsemantic sizing placeholder.",
                dependence_risks=["Fresh semantic selection required."],
            ),
            FocusedComparisonBlock(
                block_id="sizing_block_three",
                question="Nonsemantic sizing placeholder.",
                case_refs=refs[6:10],
                rationale="Nonsemantic sizing placeholder.",
                dependence_risks=["Fresh semantic selection required."],
            ),
        ],
        dependence_edges=[
            CaseDependenceEdge(
                left_ref=refs[0],
                right_ref=refs[1],
                relationship="other_plausible_dependence",
                implication="Nonsemantic sizing placeholder.",
            )
        ],
        partition_sensitivity=[
            HypothesisPartitionSensitivity(
                explanation_family=f"Nonsemantic sizing family {index}.",
                split_variants=["variant_a", "variant_b"],
                stable_parent_claim="Nonsemantic sizing placeholder.",
                sensitivity_risk="Fresh semantic selection required.",
            )
            for index in range(1, 3)
        ],
        set_rationale="Nonsemantic sizing placeholder.",
        selection_limitations=["Fresh semantic selection required."],
        non_claims=["This placeholder is not a case selection."],
    )


class SelectionExecutionTask(StrictStudyModel):
    task_id: SelectionTaskId
    ordinal: int = Field(ge=1, le=4)
    depends_on: list[str]
    response_schema: str = Field(min_length=1)
    response_schema_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_path: str = Field(min_length=1)
    prompt_file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    prompt_characters: int = Field(ge=1)
    max_output_tokens: int = Field(ge=1)
    prompt_measurement_uses_semantic_placeholders: bool


class TenCaseSelectionExecutionPlan(StrictStudyModel):
    schema_version: Literal["plan044-ten-case-selection-execution-plan/v1"]
    model: Literal["openrouter/openai/gpt-5.6-luna"]
    reasoning_effort: Literal["medium"]
    tasks: list[SelectionExecutionTask] = Field(min_length=4, max_length=4)
    conservative_input_token_bound: int
    maximum_output_token_bound: int
    base_cost_bound_usd: float
    contingency_multiplier: float
    aggregate_admission_cap_usd: float
    paid_exposure_authorized: Literal[False]

    @model_validator(mode="after")
    def _bounded_ordered_plan(self) -> TenCaseSelectionExecutionPlan:
        if [item.ordinal for item in self.tasks] != [1, 2, 3, 4]:
            raise ValueError("selection tasks must retain exact execution order")
        if self.contingency_multiplier != COST_CONTINGENCY_MULTIPLIER:
            raise ValueError("selection contingency multiplier drift")
        if self.aggregate_admission_cap_usd != AGGREGATE_ADMISSION_CAP_USD:
            raise ValueError("selection admission cap drift")
        if self.base_cost_bound_usd * self.contingency_multiplier > 0.5:
            raise ValueError("selection cost bound exceeds frozen admission cap")
        return self


def compile_selection_execution_plan(
    *,
    design: TenCaseSelectionDesign,
    packet: PreOutcomeFinalistPacket,
    cases: Sequence[CaseDefinition],
) -> TenCaseSelectionExecutionPlan:
    """Compile a bounded four-call provider-free plan; never dispatch a model.

    The repair call is conditional at runtime but is included in the maximum
    cost and prompt-size envelope so admission never depends on a lucky first
    proposal.
    """

    matrix_prompt = render_preoutcome_matrix_prompt(
        design=design, packet=packet, cases=cases
    )
    matrix = transport_matrix_for_sizing(design=design, packet=packet)
    outcomes = outcome_join_payload(packet=packet, cases=cases)
    selection_prompt = render_ten_case_selection_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
    )
    proposal = transport_proposal_for_sizing(
        design=design, packet=packet, matrix=matrix
    )
    repair_prompt = render_ten_case_selection_repair_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
        candidate=proposal,
        violation="Nonsemantic sizing placeholder violation.",
    )
    review_prompt = render_ten_case_selection_prompt(
        design=design,
        packet=packet,
        matrix=matrix,
        outcomes=outcomes,
        reviewer=True,
        proposal=proposal,
    )
    specifications: list[
        tuple[
            SelectionTaskId,
            list[str],
            type[StrictStudyModel],
            Path,
            str,
            int,
            bool,
        ]
    ] = [
        (
            "preoutcome_matrix",
            [],
            PreOutcomeSelectionMatrix,
            PREOUTCOME_PROMPT_PATH,
            matrix_prompt,
            20_000,
            False,
        ),
        (
            "ten_case_selection",
            ["preoutcome_matrix"],
            TenCaseSelectionProposal,
            SELECTION_PROMPT_PATH,
            selection_prompt,
            20_000,
            True,
        ),
        (
            "selection_repair",
            ["ten_case_selection"],
            TenCaseSelectionProposal,
            SELECTION_REPAIR_PROMPT_PATH,
            repair_prompt,
            20_000,
            True,
        ),
        (
            "selection_review",
            ["selection_repair"],
            TenCaseSelectionReview,
            SELECTION_PROMPT_PATH,
            review_prompt,
            16_000,
            True,
        ),
    ]
    tasks = []
    for ordinal, specification in enumerate(specifications, start=1):
        task_id, dependencies, schema, prompt_path, prompt, max_tokens, placeholder = (
            specification
        )
        tasks.append(
            SelectionExecutionTask(
                task_id=task_id,
                ordinal=ordinal,
                depends_on=dependencies,
                response_schema=schema.__name__,
                response_schema_sha256=artifact_sha256(schema.model_json_schema()),
                prompt_path=str(prompt_path.relative_to(Path(__file__).parent)),
                prompt_file_sha256=sha256_path(prompt_path),
                prompt_sha256=(
                    None
                    if placeholder
                    else hashlib.sha256(prompt.encode("utf-8")).hexdigest()
                ),
                prompt_characters=len(prompt),
                max_output_tokens=max_tokens,
                prompt_measurement_uses_semantic_placeholders=placeholder,
            )
        )
    input_bound = len(matrix_prompt) + MAX_RENDERED_PROMPT_CHARS * 3
    output_bound = sum(item.max_output_tokens for item in tasks)
    return TenCaseSelectionExecutionPlan(
        schema_version="plan044-ten-case-selection-execution-plan/v1",
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
        tasks=tasks,
        conservative_input_token_bound=input_bound,
        maximum_output_token_bound=output_bound,
        base_cost_bound_usd=(
            input_bound * INPUT_COST_PER_TOKEN_USD
            + output_bound * OUTPUT_COST_PER_TOKEN_USD
        ),
        contingency_multiplier=COST_CONTINGENCY_MULTIPLIER,
        aggregate_admission_cap_usd=AGGREGATE_ADMISSION_CAP_USD,
        paid_exposure_authorized=False,
    )


def packet_json(packet: PreOutcomeFinalistPacket) -> str:
    return json.dumps(packet.model_dump(mode="json"), indent=2) + "\n"
